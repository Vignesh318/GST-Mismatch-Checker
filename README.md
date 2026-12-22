# GST Mismatch Checker

A Streamlit application to compare Purchase Registers with GSTR-2B data to identify mismatches, missing entries, and potential tax risks.

## Features

- **Automated Matching**: Matches invoices based on GSTIN and Invoice Number.
- **Tolerance Support**: Handles rounding differences with configurable tolerance.
- **Fuzzy Matching**: Identifies potential matches with slight invoice number variations.
- **Risk Analysis**: Calculates and visualizes tax at risk per supplier.
- **Export**: Generates a detailed Excel report of the analysis.

## Installation

1. Clone the repository or download the files.
2. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

1. Run the Streamlit app:
   ```bash
   python -m streamlit run app.py
   ```
2. Upload your **Purchase Register** (CSV or XLSX).
3. Upload your **GSTR-2B** (CSV or XLSX).
4. Map the columns of your Purchase Register if they are not automatically detected.
5. Click **Run Analysis**.

## Column Mapping

The tool requires the following columns from the Purchase Register:
- Supplier GSTIN
- Supplier Name
- Invoice Number
- Invoice Date
- Taxable Value
- IGST, CGST, SGST

GSTR-2B files are expected to have standard GST portal column names.

## Privacy

Everything runs locally in your browser/Streamlit environment. No data is uploaded to any external servers.
