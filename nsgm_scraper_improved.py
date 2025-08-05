from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import pandas as pd
import time
import json

def setup_driver():
    """Setup Chrome driver with optimized options"""
    options = webdriver.ChromeOptions()
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    
    driver = webdriver.Chrome(options=options)
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    return driver

def wait_for_table_load(driver, wait, table_id, timeout=10):
    """Wait for table to be fully loaded with data"""
    try:
        # Wait for table presence
        wait.until(EC.presence_of_element_located((By.ID, table_id)))
        
        # Wait for rows to be present
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                table = driver.find_element(By.ID, table_id)
                rows = table.find_elements(By.XPATH, ".//tbody//tr")
                if len(rows) > 1:  # More than just header
                    # Check if first row has actual data
                    first_row_cells = rows[0].find_elements(By.TAG_NAME, 'td')
                    if first_row_cells and any(cell.text.strip() for cell in first_row_cells):
                        return True
            except:
                pass
            time.sleep(0.5)
        return False
    except:
        return False

def maximize_entries(driver, wait, dropdown_xpath):
    """Maximize table entries using custom dropdown"""
    try:
        print(f"Attempting to maximize entries using dropdown: {dropdown_xpath}")
        
        # Wait for dropdown to be present and clickable
        dropdown_element = wait.until(EC.element_to_be_clickable((By.XPATH, dropdown_xpath)))
        
        # Check if it's a standard select element first
        try:
            if dropdown_element.tag_name.lower() == 'select':
                select = Select(dropdown_element)
                options = [opt.text.strip() for opt in select.options if opt.text.strip()]
                print(f"Standard select - Available options: {options}")
                
                # Select maximum entries
                if '100' in options:
                    select.select_by_visible_text('100')
                    print("Selected 100 entries")
                elif 'All' in options:
                    select.select_by_visible_text('All')
                    print("Selected All entries")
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
                        print(f"Selected {max_val} entries")
                
                return True
        except:
            pass
        
        # Handle custom dropdown (DataTables style)
        try:
            # Click the dropdown to open it
            driver.execute_script("arguments[0].scrollIntoView(true);", dropdown_element)
            time.sleep(1)
            dropdown_element.click()
            time.sleep(1)
            
            # Look for dropdown options
            # Try different selectors for DataTables dropdown options
            option_selectors = [
                f"{dropdown_xpath}//option",
                f"{dropdown_xpath}/option",
                "//select[contains(@name,'_length')]//option",
                "//option[contains(text(),'100')]",
                "//option[text()='100']"
            ]
            
            for selector in option_selectors:
                try:
                    options = driver.find_elements(By.XPATH, selector)
                    if options:
                        print(f"Found {len(options)} options using selector: {selector}")
                        option_texts = [opt.text.strip() for opt in options]
                        print(f"Available options: {option_texts}")
                        
                        # Try to select 100 entries
                        for option in options:
                            if option.text.strip() == '100':
                                option.click()
                                print("Successfully selected 100 entries")
                                time.sleep(2)  # Wait for table to reload
                                return True
                        
                        # If 100 not found, try -1 (All) or highest number
                        for option in options:
                            if option.text.strip() in ['-1', 'All']:
                                option.click()
                                print(f"Selected 'All' entries")
                                time.sleep(2)
                                return True
                        
                        # Try highest number
                        numbers = []
                        for option in options:
                            try:
                                text = option.text.strip()
                                if text.isdigit():
                                    numbers.append((int(text), option))
                            except:
                                continue
                        
                        if numbers:
                            max_val, max_option = max(numbers, key=lambda x: x[0])
                            max_option.click()
                            print(f"Selected {max_val} entries")
                            time.sleep(2)
                            return True
                        
                        break
                except Exception as e:
                    continue
            
            # Alternative approach: try to find the select element within the parent
            try:
                parent_element = dropdown_element.find_element(By.XPATH, ".//select") if dropdown_element.tag_name != 'select' else dropdown_element
                select = Select(parent_element)
                options = [opt.text.strip() for opt in select.options if opt.text.strip()]
                print(f"Found select element - Available options: {options}")
                
                if '100' in options:
                    select.select_by_visible_text('100')
                    print("Selected 100 entries via nested select")
                    time.sleep(2)
                    return True
                elif '-1' in options:
                    select.select_by_visible_text('-1')
                    print("Selected All entries (-1) via nested select")
                    time.sleep(2)
                    return True
                elif options:
                    # Try highest number
                    numbers = []
                    for opt_text in options:
                        try:
                            if opt_text.isdigit():
                                numbers.append(int(opt_text))
                        except:
                            continue
                    if numbers:
                        max_val = max(numbers)
                        select.select_by_visible_text(str(max_val))
                        print(f"Selected {max_val} entries via nested select")
                        time.sleep(2)
                        return True
            except:
                pass
                
        except Exception as e:
            print(f"Custom dropdown handling failed: {e}")
        
        return False
        
    except Exception as e:
        print(f"Failed to maximize entries: {e}")
        return False

def extract_table_headers(driver, table_id):
    """Extract headers with proper column identification"""
    try:
        table = driver.find_element(By.ID, table_id)
        
        # Try multiple header selectors
        header_selectors = [
            ".//thead//tr//th",
            ".//thead//tr//td", 
            ".//tr[1]//th",
            ".//tr[1]//td"
        ]
        
        headers = []
        for selector in header_selectors:
            try:
                header_elements = table.find_elements(By.XPATH, selector)
                if header_elements:
                    temp_headers = []
                    for i, th in enumerate(header_elements):
                        header_text = th.text.strip().replace('\n', ' ')
                        if header_text:
                            temp_headers.append(header_text)
                        else:
                            temp_headers.append(f"Column_{i+1}")
                    
                    if temp_headers and len(temp_headers) >= 3:  # Minimum expected columns
                        headers = temp_headers
                        break
            except:
                continue
        
        return headers
    except Exception as e:
        print(f"Header extraction error: {e}")
        return []

def extract_cell_data(cell, row_idx, col_idx):
    """Extract data from cell, handling special cases like tooltips"""
    try:
        cell_text = cell.text.strip()
        
        # Check for elements with title attribute (tooltips)
        try:
            title_attr = cell.get_attribute('title')
            if title_attr and title_attr.strip() and title_attr != cell_text:
                return title_attr.strip()
        except:
            pass
        
        # Check for nested elements with title
        try:
            nested_elements = cell.find_elements(By.XPATH, ".//*[@title]")
            for elem in nested_elements:
                title_text = elem.get_attribute('title')
                if title_text and title_text.strip() and title_text != cell_text:
                    return title_text.strip()
        except:
            pass
        
        # Check for "multiple" indicator and try hover
        if "multiple" in cell_text.lower() or len(cell_text.split(',')) > 2:
            try:
                # Try hover to reveal tooltip
                actions = ActionChains(driver)
                actions.move_to_element(cell).perform()
                time.sleep(1)
                
                # Look for visible tooltips
                tooltip_selectors = [
                    "//div[contains(@class, 'tooltip') and contains(@style, 'display: block')]",
                    "//div[contains(@class, 'ui-tooltip') and @style[contains(., 'display: block')]]",
                    "//div[@role='tooltip']"
                ]
                
                for selector in tooltip_selectors:
                    try:
                        tooltip = driver.find_element(By.XPATH, selector)
                        if tooltip.is_displayed():
                            tooltip_text = tooltip.text.strip()
                            if tooltip_text and len(tooltip_text) > len(cell_text):
                                return tooltip_text
                    except:
                        continue
            except:
                pass
        
        return cell_text
        
    except Exception as e:
        print(f"Error extracting cell data at [{row_idx}, {col_idx}]: {e}")
        return ""

def scrape_tab_data(driver, wait, tab_name, config):
    """Scrape data from a specific tab"""
    print(f"\n🔄 Processing: {tab_name}")
    
    try:
        # Click tab if needed
        if config.get("button_xpath"):
            try:
                tab_button = wait.until(EC.element_to_be_clickable((By.XPATH, config["button_xpath"])))
                driver.execute_script("arguments[0].scrollIntoView(true);", tab_button)
                time.sleep(1)
                driver.execute_script("arguments[0].click();", tab_button)
                print(f"✅ Clicked {tab_name} tab")
                time.sleep(3)
            except Exception as e:
                print(f"❌ Failed to click {tab_name} tab: {e}")
                return []
        
        # Wait for table to load
        table_id = config["table_id"]
        if not wait_for_table_load(driver, wait, table_id):
            print(f"❌ Table {table_id} failed to load")
            return []
        
        # Maximize entries using the provided XPath
        dropdown_xpath = config["dropdown_xpath"]
        if maximize_entries(driver, wait, dropdown_xpath):
            # Wait for table to reload with new data
            time.sleep(3)
            if not wait_for_table_load(driver, wait, table_id):
                print(f"⚠️ Table reload after dropdown change failed")
        
        # Extract headers
        headers = extract_table_headers(driver, table_id)
        if not headers:
            print(f"❌ No headers found for {tab_name}")
            return []
        
        print(f"📋 Headers ({len(headers)}): {headers}")
        
        # Extract data rows
        table = driver.find_element(By.ID, table_id)
        rows = table.find_elements(By.XPATH, ".//tbody//tr")
        
        if not rows:
            print(f"❌ No data rows found for {tab_name}")
            return []
        
        print(f"📊 Found {len(rows)} rows")
        
        extracted_data = []
        for row_idx, row in enumerate(rows):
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
                    
                    # Extract cell data
                    cell_value = extract_cell_data(cell, row_idx, col_idx)
                    row_data[col_name] = cell_value
                
                # Only add rows with meaningful data
                if any(value.strip() for value in row_data.values() if value):
                    row_data["Source_Tab"] = tab_name
                    extracted_data.append(row_data)
                    
            except Exception as e:
                print(f"⚠️ Error processing row {row_idx}: {e}")
                continue
        
        print(f"✅ Extracted {len(extracted_data)} valid rows from {tab_name}")
        return extracted_data
        
    except Exception as e:
        print(f"❌ Error scraping {tab_name}: {e}")
        return []

def main():
    driver = setup_driver()
    wait = WebDriverWait(driver, 20)
    
    try:
        print("🌐 Loading NSGM website...")
        driver.get("https://www.nsgm.gov.in/en/sm-stats-all")
        time.sleep(5)
        print("✅ Page loaded successfully")
        
        # Tab configuration with the provided XPaths
        tabs_config = {
            "Smart Consumer Metering": {
                "button_xpath": None,  # Default tab
                "table_id": "tableConsumer",
                "dropdown_xpath": "//*[@id='tableConsumer_length']"
            },
            "DT Metering": {
                "button_xpath": "//button[contains(text(), 'DT Metering')]",
                "table_id": "tableDT",
                "dropdown_xpath": "//*[@id='tableDT_length']"
            },
            "Feeder Monitoring": {
                "button_xpath": "//button[contains(text(), 'Feeder')]",
                "table_id": "tableFeeder",
                "dropdown_xpath": "//*[@id='tableFeeder_length']"
            }
        }
        
        all_data = []
        
        # Process each tab
        for tab_name, config in tabs_config.items():
            tab_data = scrape_tab_data(driver, wait, tab_name, config)
            all_data.extend(tab_data)
        
        # Process and save data
        if all_data:
            df = pd.DataFrame(all_data)
            
            # Clean up empty columns
            df = df.dropna(axis=1, how='all')
            
            # Remove completely empty rows
            content_cols = [col for col in df.columns if col != 'Source_Tab']
            df = df.dropna(subset=content_cols, how='all')
            
            print(f"\n📊 Final Results:")
            print(f"Total records: {len(df)}")
            print(f"Total columns: {len(df.columns)}")
            
            # Show distribution by tab
            tab_counts = df['Source_Tab'].value_counts()
            print("\n📋 Records per tab:")
            for tab, count in tab_counts.items():
                print(f"  {tab}: {count} records")
            
            # Save files
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            excel_file = f"NSGM_Complete_Data_{timestamp}.xlsx"
            csv_file = f"NSGM_Complete_Data_{timestamp}.csv"
            
            # Save with separate sheets for each tab
            with pd.ExcelWriter(excel_file, engine='openpyxl') as writer:
                # All data in one sheet
                df.to_excel(writer, sheet_name='All_Data', index=False)
                
                # Separate sheets for each tab
                for tab in df['Source_Tab'].unique():
                    tab_df = df[df['Source_Tab'] == tab].drop('Source_Tab', axis=1)
                    sheet_name = tab.replace(' ', '_')[:31]  # Excel sheet name limit
                    tab_df.to_excel(writer, sheet_name=sheet_name, index=False)
            
            df.to_csv(csv_file, index=False)
            
            print(f"\n✅ Data saved to:")
            print(f"  Excel: {excel_file}")
            print(f"  CSV: {csv_file}")
            
            # Show sample data
            print(f"\n📋 Sample data preview:")
            for tab in df['Source_Tab'].unique():
                tab_df = df[df['Source_Tab'] == tab]
                print(f"\n{tab} ({len(tab_df)} rows):")
                display_cols = [col for col in tab_df.columns if col != 'Source_Tab'][:5]
                print(tab_df[display_cols].head(2).to_string(index=False))
                
        else:
            print("❌ No data was collected from any tab")
            
    except Exception as e:
        print(f"❌ Main error: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        driver.quit()
        print("\n🔚 Browser closed")

if __name__ == "__main__":
    main()