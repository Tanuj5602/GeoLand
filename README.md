# GeoLand

**AI-Based Land Ownership Fraud Detection and Blockchain-Enabled Land Records**

## 1. Project Overview

GeoLand is a prototype system that combines machine learning, Geographic Information Systems (GIS), Optical Character Recognition (OCR), and blockchain technology to support land-record screening and document verification.

The system identifies potentially suspicious land records, analyzes parcel overlaps, extracts information from uploaded land documents, and demonstrates blockchain-based parcel registration and ownership transfer.

## 2. Project Objectives

- Detect potentially suspicious land records using machine learning.
- Analyze land parcel boundaries and identify geometric overlaps using GIS.
- Extract information from land documents using OCR.
- Compare extracted document information with available land records.
- Demonstrate parcel registration and ownership transfer using a blockchain smart contract.
- Provide an integrated Streamlit dashboard.

## 3. Technologies Used

- **Programming:** Python
- **Machine Learning:** Scikit-learn
- **Data Processing:** Pandas, NumPy
- **GIS:** GeoPandas, Shapely, Folium
- **OCR:** Tesseract OCR, Pytesseract, Pillow
- **Blockchain:** Solidity, Hardhat, Web3.py
- **Dashboard:** Streamlit

## 4. Project Structure

```text
GeoLand/
├── app/
│   └── geoland_dashboard.py
├── blockchain/
│   ├── contracts/
│   ├── test/
│   └── hardhat.config.ts
├── data/
│   ├── raw/
│   └── processed/
├── models/
│   └── geoland_model.pkl
├── OCR/
│   ├── create_sample_document.py
│   ├── extract_document.py
│   ├── verify_document.py
│   ├── sample_documents/
│   ├── extracted_text/
│   └── verification_reports/
├── reports/
├── src/
│   ├── blockchain/
│   ├── gis/
│   ├── ml/
│   └── preprocessing/
├── requirements.txt
└── README.md
```

## 5. Installation

### Prerequisites

- Python 3
- Node.js and npm
- Tesseract OCR
- Visual Studio Code (recommended)

### Python environment

Create and activate a virtual environment:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Install Python dependencies:

```powershell
pip install -r requirements.txt
```

### Tesseract OCR

Install Tesseract OCR separately on Windows.

The current project configuration uses:

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
```

If Tesseract is installed in another location, update the executable path in the Python configuration.

### Blockchain dependencies

Open the blockchain directory:

```powershell
cd blockchain
npm install
```

Return to the project root:

```powershell
cd ..
```

## 6. Running GeoLand

Start the Streamlit dashboard from the project root:

```powershell
streamlit run app/geoland_dashboard.py
```

Run the OCR sample workflow:

```powershell
python OCR/create_sample_document.py
python OCR/extract_document.py
python OCR/verify_document.py
```

### Local blockchain

Start a local Hardhat node in a separate terminal:

```powershell
cd blockchain
npx hardhat node
```

Keep this terminal running while using the blockchain integration.

Deploy the smart contract using the project's configured deployment process. Ensure the deployed contract address and ABI used by the Python application correspond to the same local network deployment.

## 7. Main Modules

### Machine Learning

Uses a trained classification model to identify potentially suspicious land records for further human review.

### GIS Analysis

Analyzes parcel geometries and identifies overlapping land boundaries.

### OCR Document Verification

Extracts fields from uploaded land-document images and compares available fields with the reference dataset.

### Blockchain

Demonstrates parcel registration, approval-based ownership transfer, and transaction recording using a smart contract.

### Streamlit Dashboard

Provides an integrated interface for exploring machine-learning results, GIS parcel analysis, blockchain information, and document verification.

## 8. Important Limitations

- The current dataset is synthetic and is intended for project demonstration.
- Machine-learning predictions are screening indicators, not proof of fraud.
- Parcel overlap may result from mapping or surveying issues and does not independently establish fraud.
- OCR extraction and matching do not establish document authenticity or legal ownership.
- Blockchain records demonstrate data integrity and transaction workflows; they do not independently establish legal title.
- The local Hardhat blockchain is a development environment, not a production land registry.

## 9. Project Status

GeoLand is an academic prototype developed for a Master's-level project. It demonstrates the integration of machine learning, GIS, OCR, and blockchain in a land-record screening workflow.