from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import pandas as pd
import time
import json
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class NSGMScraper:
    def __init__(self):
        self.driver = None
        self.wait = None
        self.tab_schemas = {
            "Smart Consumer Metering": [
                "S.No.", "State/UT", "DISCOM", "District", "City", "Total Consumers", 
                "Smart Meters Installed", "AMISP/SI", "Data on Portal (%)"
            ],
            "DT Metering": [
                "S.No.", "State/UT", "DISCOM", "District", "Total DTs", 
                "Smart Meters Installed", "AMISP/SI", "Data on Portal (%)"
            ],
            "Feeder Monitoring": [
                "S.No.", "State/UT", "DISCOM", "District", "Total Feeders", 
                "Smart Meters Installed", "AMISP/SI", "Data on Portal (%)"
            ]
        }
        
    def setup_driver(self):
        """Setup Chrome driver with optimized options"""
        options = webdriver.ChromeOptions()
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument('--disable-web-security')
        options.add_argument('--allow-running-insecure-content')
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        self.driver = webdriver.Chrome(options=options)
        self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        self.wait = WebDriverWait(self.driver, 25)
        
    def wait_for_stable_table(self, table_id, timeout=15):
        """Wait for table to be stable and fully loaded"""
        try:
            # Wait for table presence
            self.wait.until(EC.presence_of_element_located((By.ID, table_id)))
            
            # Wait for stable row count
            stable_count = 0
            previous_row_count = 0
            start_time = time.time()
            
            while time.time() - start_time < timeout:
                try:
                    table = self.driver.find_element(By.ID, table_id)
                    rows = table.find_elements(By.XPATH, ".//tbody//tr")
                    current_row_count = len(rows)
                    
                    # Check if table has meaningful data
                    if current_row_count > 0:
                        first_row_cells = rows[0].find_elements(By.TAG_NAME, 'td')
                        if first_row_cells and any(cell.text.strip() for cell in first_row_cells):
                            if current_row_count == previous_row_count:
                                stable_count += 1
                                if stable_count >= 3:  # Stable for 3 checks
                                    logger.info(f"Table {table_id} is stable with {current_row_count} rows")
                                    return True
                            else:
                                stable_count = 0
                                previous_row_count = current_row_count
                    
                except Exception as e:
                    logger.warning(f"Error checking table stability: {e}")
                
                time.sleep(1)
            
            logger.warning(f"Table {table_id} did not stabilize within timeout")
            return False
            
        except Exception as e:
            logger.error(f"Error waiting for table {table_id}: {e}")
            return False
    
    def set_dropdown_to_max(self, dropdown_id):
        """Set dropdown to maximum entries with retry logic"""
        max_retries = 3
        for attempt in range(max_retries):
            try:
                logger.info(f"Attempt {attempt + 1} to set dropdown {dropdown_id}")
                
                # Wait for dropdown to be clickable
                dropdown = self.wait.until(EC.element_to_be_clickable((By.ID, dropdown_id)))
                select = Select(dropdown)
                
                # Get available options
                options = [opt.text.strip() for opt in select.options if opt.text.strip()]
                logger.info(f"Available options: {options}")
                
                # Select maximum entries
                success = False
                if '100' in options:
                    select.select_by_visible_text('100')
                    logger.info("Selected 100 entries")
                    success = True
                elif 'All' in options:
                    select.select_by_visible_text('All')
                    logger.info("Selected All entries")
                    success = True
                else:
                    # Find highest number
                    numbers = []
                    for opt in options:
                        try:
                            if opt.isdigit():
                                numbers.append(int(opt))
                        except:
                            continue
                    if numbers:
                        max_val = max(numbers)
                        select.select_by_visible_text(str(max_val))
                        logger.info(f"Selected {max_val} entries")
                        success = True
                
                if success:
                    # Wait for page to process the change
                    time.sleep(3)
                    return True
                    
            except Exception as e:
                logger.warning(f"Dropdown attempt {attempt + 1} failed: {e}")
                time.sleep(2)
        
        logger.error(f"Failed to set dropdown {dropdown_id} after {max_retries} attempts")
        return False
    
    def extract_headers_intelligently(self, table_id, expected_schema):
        """Extract headers with intelligent matching to expected schema"""
        try:
            table = self.driver.find_element(By.ID, table_id)
            
            # Try multiple selectors for headers
            header_selectors = [
                ".//thead//tr//th",
                ".//thead//tr//td",
                ".//tr[position()=1]//th",
                ".//tr[position()=1]//td"
            ]
            
            best_headers = []
            best_match_score = 0
            
            for selector in header_selectors:
                try:
                    header_elements = table.find_elements(By.XPATH, selector)
                    if not header_elements:
                        continue
                    
                    headers = []
                    for i, elem in enumerate(header_elements):
                        header_text = elem.text.strip().replace('\n', ' ').replace('\t', ' ')
                        if header_text:
                            headers.append(header_text)
                        else:
                            headers.append(f"Column_{i+1}")
                    
                    # Calculate match score with expected schema
                    match_score = 0
                    for expected_header in expected_schema:
                        for actual_header in headers:
                            if expected_header.lower() in actual_header.lower() or actual_header.lower() in expected_header.lower():
                                match_score += 1
                                break
                    
                    if match_score > best_match_score and len(headers) >= len(expected_schema) * 0.7:
                        best_match_score = match_score
                        best_headers = headers
                        
                except Exception as e:
                    logger.warning(f"Error with selector {selector}: {e}")
                    continue
            
            if best_headers:
                logger.info(f"Best headers found (score: {best_match_score}): {best_headers}")
                return best_headers
            else:
                logger.warning("No suitable headers found, using expected schema")
                return expected_schema
                
        except Exception as e:
            logger.error(f"Header extraction error: {e}")
            return expected_schema
    
    def extract_enhanced_cell_data(self, cell, row_idx, col_idx):
        """Enhanced cell data extraction with multiple fallback methods"""
        try:
            # Method 1: Direct text
            cell_text = cell.text.strip()
            
            # Method 2: Title attribute
            try:
                title = cell.get_attribute('title')
                if title and title.strip() and len(title) > len(cell_text):
                    return title.strip()
            except:
                pass
            
            # Method 3: Data attributes
            try:
                data_attrs = ['data-original-title', 'data-title', 'data-content', 'data-tooltip']
                for attr in data_attrs:
                    value = cell.get_attribute(attr)
                    if value and value.strip() and len(value) > len(cell_text):
                        return value.strip()
            except:
                pass
            
            # Method 4: Inner HTML parsing for hidden content
            try:
                inner_html = cell.get_attribute('innerHTML')
                if 'title=' in inner_html:
                    import re
                    title_match = re.search(r'title=["\']([^"\']+)["\']', inner_html)
                    if title_match:
                        title_text = title_match.group(1)
                        if len(title_text) > len(cell_text):
                            return title_text
            except:
                pass
            
            # Method 5: Check for "multiple" and try enhanced hover
            if "multiple" in cell_text.lower() or (cell_text and len(cell_text.split(',')) > 2):
                enhanced_text = self.try_enhanced_hover(cell)
                if enhanced_text and len(enhanced_text) > len(cell_text):
                    return enhanced_text
            
            return cell_text
            
        except Exception as e:
            logger.warning(f"Error extracting cell data at [{row_idx}, {col_idx}]: {e}")
            return ""
    
    def try_enhanced_hover(self, cell):
        """Enhanced hover technique to extract tooltip content"""
        try:
            # Scroll element into view
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", cell)
            time.sleep(0.5)
            
            # Multiple hover attempts
            actions = ActionChains(self.driver)
            
            # Try different hover positions
            hover_positions = [
                lambda: actions.move_to_element(cell).perform(),
                lambda: actions.move_to_element_with_offset(cell, 5, 5).perform(),
                lambda: actions.move_to_element_with_offset(cell, -5, -5).perform()
            ]
            
            for position_func in hover_positions:
                try:
                    position_func()
                    time.sleep(1.5)
                    
                    # Enhanced tooltip selectors
                    tooltip_selectors = [
                        "//div[contains(@class, 'tooltip') and contains(@style, 'display: block')]//div[contains(@class, 'tooltip-inner')]",
                        "//div[contains(@class, 'ui-tooltip') and @style[contains(., 'display: block')]]",
                        "//div[@role='tooltip' and contains(@style, 'display: block')]",
                        "//div[contains(@class, 'popover') and contains(@style, 'display: block')]//div[contains(@class, 'popover-content')]",
                        "//*[contains(@class, 'tooltip') and @style[contains(., 'opacity: 1')]]",
                        "//*[@data-bs-original-title and @aria-describedby]"
                    ]
                    
                    for selector in tooltip_selectors:
                        try:
                            tooltip = self.driver.find_element(By.XPATH, selector)
                            if tooltip.is_displayed():
                                tooltip_text = tooltip.text.strip()
                                if tooltip_text and len(tooltip_text) > 10:  # Meaningful content
                                    logger.info(f"Extracted tooltip: {tooltip_text[:50]}...")
                                    return tooltip_text
                        except:
                            continue
                            
                except Exception as e:
                    continue
            
            # Try click to reveal content
            try:
                original_text = cell.text.strip()
                cell.click()
                time.sleep(1)
                
                # Check if content changed
                new_text = cell.text.strip()
                if new_text != original_text and len(new_text) > len(original_text):
                    return new_text
                    
            except:
                pass
            
            return None
            
        except Exception as e:
            logger.warning(f"Enhanced hover failed: {e}")
            return None
    
    def scrape_tab_with_validation(self, tab_name, config):
        """Scrape tab data with comprehensive validation"""
        logger.info(f"\n🔄 Processing: {tab_name}")
        
        try:
            # Click tab if needed
            if config.get("button_xpath"):
                try:
                    # Wait for tab button to be present and clickable
                    tab_button = self.wait.until(EC.element_to_be_clickable((By.XPATH, config["button_xpath"])))
                    
                    # Scroll to tab and click
                    self.driver.execute_script("arguments[0].scrollIntoView(true);", tab_button)
                    time.sleep(1)
                    
                    # Try multiple click methods
                    click_methods = [
                        lambda: tab_button.click(),
                        lambda: self.driver.execute_script("arguments[0].click();", tab_button),
                        lambda: ActionChains(self.driver).move_to_element(tab_button).click().perform()
                    ]
                    
                    for method in click_methods:
                        try:
                            method()
                            logger.info(f"✅ Clicked {tab_name} tab")
                            time.sleep(3)
                            break
                        except:
                            continue
                    else:
                        raise Exception("All click methods failed")
                        
                except Exception as e:
                    logger.error(f"❌ Failed to click {tab_name} tab: {e}")
                    return []
            
            # Wait for table to be stable
            table_id = config["table_id"]
            if not self.wait_for_stable_table(table_id):
                logger.error(f"❌ Table {table_id} failed to load properly")
                return []
            
            # Set dropdown to maximum entries
            dropdown_id = config["dropdown_id"]
            if self.set_dropdown_to_max(dropdown_id):
                # Wait for table to reload and stabilize
                if not self.wait_for_stable_table(table_id):
                    logger.warning(f"⚠️ Table failed to stabilize after dropdown change")
            
            # Extract headers with intelligent matching
            expected_schema = self.tab_schemas.get(tab_name, [])
            headers = self.extract_headers_intelligently(table_id, expected_schema)
            
            if not headers:
                logger.error(f"❌ No headers found for {tab_name}")
                return []
            
            logger.info(f"📋 Headers ({len(headers)}): {headers[:5]}...")  # Show first 5
            
            # Extract data rows
            table = self.driver.find_element(By.ID, table_id)
            rows = table.find_elements(By.XPATH, ".//tbody//tr")
            
            if not rows:
                logger.error(f"❌ No data rows found for {tab_name}")
                return []
            
            logger.info(f"📊 Found {len(rows)} rows to process")
            
            # Process rows with progress logging
            extracted_data = []
            for row_idx, row in enumerate(rows):
                if row_idx % 20 == 0:
                    logger.info(f"Processing row {row_idx + 1}/{len(rows)}")
                
                try:
                    cells = row.find_elements(By.TAG_NAME, 'td')
                    if not cells:
                        continue
                    
                    row_data = {}
                    for col_idx, cell in enumerate(cells):
                        # Get column name
                        if col_idx < len(headers):
                            col_name = headers[col_idx]
                        else:
                            col_name = f"Extra_Column_{col_idx+1}"
                        
                        # Extract cell data with enhanced methods
                        cell_value = self.extract_enhanced_cell_data(cell, row_idx, col_idx)
                        row_data[col_name] = cell_value
                    
                    # Validate row has meaningful data
                    non_empty_values = [v for v in row_data.values() if v and v.strip()]
                    if len(non_empty_values) >= len(headers) * 0.3:  # At least 30% of columns have data
                        row_data["Source_Tab"] = tab_name
                        extracted_data.append(row_data)
                        
                except Exception as e:
                    logger.warning(f"⚠️ Error processing row {row_idx}: {e}")
                    continue
            
            logger.info(f"✅ Extracted {len(extracted_data)} valid rows from {tab_name}")
            
            # Validate data quality
            if extracted_data:
                avg_columns_per_row = sum(len([v for v in row.values() if v and v.strip()]) for row in extracted_data) / len(extracted_data)
                logger.info(f"📊 Average columns with data per row: {avg_columns_per_row:.1f}")
                
                # Check for suspicious patterns
                if len(extracted_data) < 10:
                    logger.warning(f"⚠️ Only {len(extracted_data)} rows extracted for {tab_name} - this seems low")
                
            return extracted_data
            
        except Exception as e:
            logger.error(f"❌ Error scraping {tab_name}: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def run(self):
        """Main execution function"""
        try:
            self.setup_driver()
            
            logger.info("🌐 Loading NSGM website...")
            self.driver.get("https://www.nsgm.gov.in/en/sm-stats-all")
            time.sleep(5)
            logger.info("✅ Page loaded successfully")
            
            # Tab configuration
            tabs_config = {
                "Smart Consumer Metering": {
                    "button_xpath": None,  # Default tab
                    "table_id": "tableConsumer",
                    "dropdown_id": "tableConsumer_length"
                },
                "DT Metering": {
                    "button_xpath": "//button[contains(text(), 'DT Metering')]",
                    "table_id": "tableDT",
                    "dropdown_id": "tableDT_length"
                },
                "Feeder Monitoring": {
                    "button_xpath": "//button[contains(text(), 'Feeder')]",
                    "table_id": "tableFeeder",
                    "dropdown_id": "tableFeeder_length"
                }
            }
            
            all_data = []
            
            # Process each tab
            for tab_name, config in tabs_config.items():
                logger.info(f"\n{'='*60}")
                logger.info(f"Processing: {tab_name}")
                logger.info(f"{'='*60}")
                
                tab_data = self.scrape_tab_with_validation(tab_name, config)
                all_data.extend(tab_data)
                
                # Log intermediate results
                logger.info(f"Total data collected so far: {len(all_data)} records")
            
            # Process and save results
            if all_data:
                df = pd.DataFrame(all_data)
                
                # Data cleaning
                df = df.dropna(axis=1, how='all')  # Remove empty columns
                content_cols = [col for col in df.columns if col != 'Source_Tab']
                df = df.dropna(subset=content_cols, how='all')  # Remove empty rows
                
                # Results summary
                logger.info(f"\n📊 FINAL RESULTS:")
                logger.info(f"Total records: {len(df)}")
                logger.info(f"Total columns: {len(df.columns)}")
                
                tab_counts = df['Source_Tab'].value_counts()
                logger.info("\n📋 Records per tab:")
                for tab, count in tab_counts.items():
                    logger.info(f"  {tab}: {count} records")
                
                # Data quality report
                logger.info(f"\n🔍 Data Quality Report:")
                for tab in df['Source_Tab'].unique():
                    tab_df = df[df['Source_Tab'] == tab]
                    if len(tab_df) > 0:
                        avg_filled = tab_df.count(axis=1).mean()
                        logger.info(f"  {tab}: avg {avg_filled:.1f} columns filled per row")
                
                # Save files with timestamp
                timestamp = time.strftime("%Y%m%d_%H%M%S")
                excel_file = f"NSGM_Enhanced_Data_{timestamp}.xlsx"
                csv_file = f"NSGM_Enhanced_Data_{timestamp}.csv"
                
                # Enhanced Excel export with formatting
                with pd.ExcelWriter(excel_file, engine='openpyxl') as writer:
                    # All data sheet
                    df.to_excel(writer, sheet_name='All_Data', index=False)
                    
                    # Individual tab sheets
                    for tab in df['Source_Tab'].unique():
                        tab_df = df[df['Source_Tab'] == tab].drop('Source_Tab', axis=1)
                        sheet_name = tab.replace(' ', '_')[:31]
                        tab_df.to_excel(writer, sheet_name=sheet_name, index=False)
                        
                        # Auto-adjust column widths
                        worksheet = writer.sheets[sheet_name]
                        for column in worksheet.columns:
                            max_length = 0
                            column_letter = column[0].column_letter
                            for cell in column:
                                try:
                                    if len(str(cell.value)) > max_length:
                                        max_length = len(str(cell.value))
                                except:
                                    pass
                            adjusted_width = min(max_length + 2, 50)
                            worksheet.column_dimensions[column_letter].width = adjusted_width
                
                # Save CSV
                df.to_csv(csv_file, index=False)
                
                logger.info(f"\n✅ Data saved to:")
                logger.info(f"  Excel: {excel_file}")
                logger.info(f"  CSV: {csv_file}")
                
                # Show sample data
                logger.info(f"\n📋 Sample data preview:")
                for tab in df['Source_Tab'].unique():
                    tab_df = df[df['Source_Tab'] == tab]
                    logger.info(f"\n{tab} ({len(tab_df)} rows):")
                    display_cols = [col for col in tab_df.columns if col != 'Source_Tab'][:5]
                    sample = tab_df[display_cols].head(2)
                    logger.info(f"{sample.to_string(index=False)}")
                    
            else:
                logger.error("❌ No data was collected from any tab")
                
        except Exception as e:
            logger.error(f"❌ Main execution error: {e}")
            import traceback
            traceback.print_exc()
            
        finally:
            if self.driver:
                self.driver.quit()
                logger.info("\n🔚 Browser closed")

if __name__ == "__main__":
    scraper = NSGMScraper()
    scraper.run()