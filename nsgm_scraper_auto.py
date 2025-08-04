from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
import pandas as pd
import time
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def setup_driver_auto():
    """Setup Chrome driver with automatic driver management"""
    try:
        # Automatically download and setup ChromeDriver
        service = Service(ChromeDriverManager().install())
        
        options = webdriver.ChromeOptions()
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        driver = webdriver.Chrome(service=service, options=options)
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        return driver
    except Exception as e:
        logger.error(f"Failed to setup Chrome driver: {e}")
        raise

def wait_for_table_stable(driver, wait, table_id, timeout=15):
    """Wait for table to be stable with data"""
    try:
        wait.until(EC.presence_of_element_located((By.ID, table_id)))
        
        stable_count = 0
        previous_row_count = 0
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            try:
                table = driver.find_element(By.ID, table_id)
                rows = table.find_elements(By.XPATH, ".//tbody//tr")
                current_row_count = len(rows)
                
                if current_row_count > 0:
                    # Check if first row has data
                    first_row = rows[0].find_elements(By.TAG_NAME, 'td')
                    if first_row and any(cell.text.strip() for cell in first_row):
                        if current_row_count == previous_row_count:
                            stable_count += 1
                            if stable_count >= 2:  # Stable for 2 checks
                                return True
                        else:
                            stable_count = 0
                            previous_row_count = current_row_count
                
            except:
                pass
            
            time.sleep(1)
        
        return False
    except:
        return False

def maximize_table_entries(driver, wait, dropdown_id):
    """Maximize table entries using dropdown"""
    try:
        dropdown = wait.until(EC.element_to_be_clickable((By.ID, dropdown_id)))
        select = Select(dropdown)
        
        options = [opt.text.strip() for opt in select.options if opt.text.strip()]
        logger.info(f"Dropdown options: {options}")
        
        if '100' in options:
            select.select_by_visible_text('100')
            logger.info("Selected 100 entries")
            return True
        elif 'All' in options:
            select.select_by_visible_text('All')
            logger.info("Selected All entries")
            return True
        else:
            # Find highest number
            numbers = [int(opt) for opt in options if opt.isdigit()]
            if numbers:
                max_val = max(numbers)
                select.select_by_visible_text(str(max_val))
                logger.info(f"Selected {max_val} entries")
                return True
        
        return False
    except Exception as e:
        logger.warning(f"Failed to maximize entries: {e}")
        return False

def extract_table_data(driver, table_id):
    """Extract all data from a table"""
    try:
        table = driver.find_element(By.ID, table_id)
        
        # Extract headers
        headers = []
        header_selectors = [".//thead//tr//th", ".//tr[1]//th", ".//tr[1]//td"]
        
        for selector in header_selectors:
            try:
                header_elements = table.find_elements(By.XPATH, selector)
                if header_elements:
                    headers = [elem.text.strip() or f"Column_{i+1}" for i, elem in enumerate(header_elements)]
                    if len(headers) >= 3:  # Reasonable number of columns
                        break
            except:
                continue
        
        if not headers:
            logger.warning("No headers found")
            return []
        
        logger.info(f"Headers: {headers}")
        
        # Extract data rows
        rows = table.find_elements(By.XPATH, ".//tbody//tr")
        data = []
        
        for row_idx, row in enumerate(rows):
            try:
                cells = row.find_elements(By.TAG_NAME, 'td')
                if not cells:
                    continue
                
                row_data = {}
                for col_idx, cell in enumerate(cells):
                    col_name = headers[col_idx] if col_idx < len(headers) else f"Column_{col_idx+1}"
                    
                    # Try multiple methods to get cell value
                    cell_value = cell.text.strip()
                    
                    # Check for title attribute (tooltips)
                    try:
                        title = cell.get_attribute('title')
                        if title and len(title) > len(cell_value):
                            cell_value = title.strip()
                    except:
                        pass
                    
                    row_data[col_name] = cell_value
                
                # Only add rows with meaningful data
                if any(value.strip() for value in row_data.values()):
                    data.append(row_data)
                    
            except Exception as e:
                logger.warning(f"Error processing row {row_idx}: {e}")
                continue
        
        logger.info(f"Extracted {len(data)} rows")
        return data
        
    except Exception as e:
        logger.error(f"Error extracting table data: {e}")
        return []

def scrape_nsgm_data():
    """Main function to scrape NSGM data"""
    driver = setup_driver_auto()
    wait = WebDriverWait(driver, 20)
    
    try:
        logger.info("Loading NSGM website...")
        driver.get("https://www.nsgm.gov.in/en/sm-stats-all")
        time.sleep(5)
        
        # Tab configurations
        tabs = {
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
        
        for tab_name, config in tabs.items():
            logger.info(f"\n{'='*50}")
            logger.info(f"Processing: {tab_name}")
            logger.info(f"{'='*50}")
            
            try:
                # Click tab if needed
                if config["button_xpath"]:
                    try:
                        tab_button = wait.until(EC.element_to_be_clickable((By.XPATH, config["button_xpath"])))
                        driver.execute_script("arguments[0].scrollIntoView(true);", tab_button)
                        time.sleep(1)
                        tab_button.click()
                        logger.info(f"Clicked {tab_name} tab")
                        time.sleep(3)
                    except Exception as e:
                        logger.error(f"Failed to click {tab_name} tab: {e}")
                        continue
                
                # Wait for table to load
                if not wait_for_table_stable(driver, wait, config["table_id"]):
                    logger.error(f"Table failed to load for {tab_name}")
                    continue
                
                # Maximize entries
                if maximize_table_entries(driver, wait, config["dropdown_id"]):
                    time.sleep(3)  # Wait for reload
                    wait_for_table_stable(driver, wait, config["table_id"])
                
                # Extract data
                tab_data = extract_table_data(driver, config["table_id"])
                
                # Add source information
                for row in tab_data:
                    row["Source_Tab"] = tab_name
                
                all_data.extend(tab_data)
                logger.info(f"Collected {len(tab_data)} rows from {tab_name}")
                
            except Exception as e:
                logger.error(f"Error processing {tab_name}: {e}")
                continue
        
        # Save results
        if all_data:
            df = pd.DataFrame(all_data)
            df = df.dropna(axis=1, how='all')  # Remove empty columns
            
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            excel_file = f"NSGM_Data_{timestamp}.xlsx"
            csv_file = f"NSGM_Data_{timestamp}.csv"
            
            # Save to Excel with separate sheets
            with pd.ExcelWriter(excel_file, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='All_Data', index=False)
                
                for tab in df['Source_Tab'].unique():
                    tab_df = df[df['Source_Tab'] == tab].drop('Source_Tab', axis=1)
                    sheet_name = tab.replace(' ', '_')[:31]
                    tab_df.to_excel(writer, sheet_name=sheet_name, index=False)
            
            df.to_csv(csv_file, index=False)
            
            logger.info(f"\n✅ SUCCESS!")
            logger.info(f"Total records: {len(df)}")
            logger.info(f"Records per tab:")
            for tab, count in df['Source_Tab'].value_counts().items():
                logger.info(f"  {tab}: {count}")
            logger.info(f"\nFiles saved:")
            logger.info(f"  Excel: {excel_file}")
            logger.info(f"  CSV: {csv_file}")
            
        else:
            logger.error("❌ No data collected")
            
    except Exception as e:
        logger.error(f"Main error: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        driver.quit()
        logger.info("Browser closed")

if __name__ == "__main__":
    scrape_nsgm_data()