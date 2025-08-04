# NSGM Smart Metering Data Scraper

A robust Python scraper for extracting smart metering data from the NSGM (National Smart Grid Mission) website dashboard.

## Features

- **Complete Data Extraction**: Scrapes all 100+ entries from each tab (Consumer Metering, DT Metering, Feeder Monitoring)
- **Column Accuracy**: Properly handles different table structures for each tab
- **Tooltip Extraction**: Captures detailed information from "multiple" cells and tooltips
- **Multiple Output Formats**: Saves data in both Excel (with separate sheets) and CSV formats
- **Robust Error Handling**: Handles network issues, timeouts, and data loading problems
- **Progress Logging**: Detailed logging of the scraping process
- **Auto Driver Management**: Automatically downloads and manages ChromeDriver

## Installation

1. **Install Python dependencies:**
```bash
pip install -r requirements.txt
```

2. **Install Chrome Browser** (if not already installed)
   - The scraper requires Google Chrome to be installed on your system
   - ChromeDriver will be automatically downloaded and managed

## Usage

### Quick Start (Recommended)

For the easiest experience, use the auto-managed version:

```bash
python nsgm_scraper_auto.py
```

This version automatically:
- Downloads and sets up ChromeDriver
- Handles all the complexity
- Provides clear progress updates
- Saves results with timestamps

### Advanced Usage

For more control and advanced features:

```bash
python nsgm_scraper_advanced.py
```

This version includes:
- Enhanced tooltip extraction
- Data validation and quality checks
- Intelligent header matching
- Detailed data quality reports

### Basic Version

For a simpler, more understandable implementation:

```bash
python nsgm_scraper_improved.py
```

## Output Files

The scraper generates two types of output files:

### Excel File (`NSGM_Data_YYYYMMDD_HHMMSS.xlsx`)
- **All_Data** sheet: Combined data from all tabs
- **Smart_Consumer_Metering** sheet: Consumer metering data only
- **DT_Metering** sheet: Distribution Transformer data only  
- **Feeder_Monitoring** sheet: Feeder monitoring data only

### CSV File (`NSGM_Data_YYYYMMDD_HHMMSS.csv`)
- Combined data with source tab information

## Key Improvements Over Original Code

### 1. **Fixed Column Mismatch Issues**
- Intelligent header detection for each tab
- Proper handling of different table structures
- No more empty extra columns

### 2. **Complete Data Extraction**
- Proper wait mechanisms for table loading
- Reliable dropdown selection to show 100 entries
- Validation that all data is actually loaded

### 3. **Enhanced Tooltip Extraction**
- Multiple methods to extract "multiple" cell content
- Hover actions to reveal hidden information
- Fallback mechanisms for different tooltip implementations

### 4. **Performance Optimizations**
- Reduced unnecessary waits
- Parallel processing where possible
- More efficient element selection

### 5. **Better Error Handling**
- Comprehensive try-catch blocks
- Graceful failure handling
- Detailed error logging

## Troubleshooting

### Common Issues

1. **ChromeDriver Issues**
   - Use `nsgm_scraper_auto.py` for automatic driver management
   - Ensure Chrome browser is installed and updated

2. **Slow Performance**
   - Check your internet connection
   - The website can be slow during peak hours
   - Try running during off-peak times

3. **Incomplete Data**
   - The advanced version includes data validation
   - Check the logs for any error messages
   - Some rows might be filtered out if they're completely empty

4. **Website Changes**
   - If the website structure changes, the table IDs or button selectors might need updating
   - Check the browser console for any JavaScript errors

### Configuration

You can modify the tab configurations in the code:

```python
tabs_config = {
    "Smart Consumer Metering": {
        "button_xpath": None,  # Default tab
        "table_id": "tableConsumer",
        "dropdown_id": "tableConsumer_length"
    },
    # Add more tabs as needed
}
```

## Data Quality

The scraper includes several data quality measures:

- **Row Validation**: Only includes rows with meaningful data
- **Column Mapping**: Properly maps data to correct column headers
- **Duplicate Detection**: Removes completely empty rows and columns
- **Progress Tracking**: Shows extraction progress for large datasets

## Dependencies

- `selenium`: Web automation and scraping
- `pandas`: Data manipulation and export
- `openpyxl`: Excel file handling
- `webdriver-manager`: Automatic ChromeDriver management

## License

This project is for educational and research purposes. Please respect the NSGM website's terms of service and use responsibly.

## Contributing

Feel free to submit issues and enhancement requests. When contributing:

1. Test your changes with the actual NSGM website
2. Update documentation for any new features
3. Follow the existing code style and logging patterns

## Support

If you encounter issues:

1. Check the console logs for detailed error messages
2. Verify your internet connection and Chrome installation
3. Try the auto-managed version if having driver issues
4. Report bugs with complete error logs and system information