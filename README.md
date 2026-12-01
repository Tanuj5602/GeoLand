# GeoLand – AI-Based Land Ownership Fraud Detection and Blockchain-Enabled Land Records

**MSc Data Science Project**

GeoLand is an academic prototype designed to support land ownership fraud screening through blockchain-based record management, document verification, Optical Character Recognition (OCR), Machine Learning, and Geographic Information System (GIS) analysis.

The project demonstrates how multiple technologies can be integrated to improve the traceability, integrity, and analysis of land records.

> **Note:** GeoLand is an academic prototype. It is not a government land registry system and does not independently establish legal ownership or prove that a land document is authentic.

---

## 1. Project Overview

Land record management can face challenges such as document tampering, duplicate ownership claims, unclear transaction histories, and limited transparency.

GeoLand explores a technology-based approach to these challenges by combining:

- Blockchain for recording registration and ownership-transfer transactions.
- SHA-256 hashing for document integrity verification.
- OCR for extracting information from uploaded documents.
- Machine Learning for identifying potentially suspicious land records.
- GIS for visualizing parcels and identifying possible spatial overlaps.
- A Streamlit dashboard for interacting with the system.

The system is developed as a local academic demonstration using a simulated blockchain environment and sample datasets.

## 2. Project Objectives

1. Develop a blockchain-based prototype for land registration and ownership transfers.
2. Verify document integrity using SHA-256 hashing.
3. Extract text from land documents using OCR.
4. Apply Machine Learning to identify potentially risky land records.
5. Use GIS analysis to identify possible parcel overlaps.
6. Provide a dashboard for interacting with the different system modules.

## 3. Key Features

### Land Registration
- Register sample land parcels.
- Store parcel information in the database.
- Record relevant registration information on the blockchain.

### Blockchain-Based Ownership Transfer
- Support seller-initiated ownership transfer requests.
- Allow buyer approval or rejection.
- Require registrar approval for transfer completion.
- Maintain transaction records and event history.

### Document Integrity Verification
- Generate SHA-256 hashes for registered documents.
- Compare uploaded documents against registered hashes.
- Identify whether the uploaded file matches the registered version.

### OCR-Based Document Extraction
- Extract text from PDF and image documents.
- Support document-processing workflows.
- Use extracted information for further analysis.

### AI-Based Risk Analysis
- Use a Logistic Regression classification model.
- Analyse sample land-record features.
- Generate risk predictions to support manual review.

### GIS-Based Parcel Analysis
- Visualize sample land parcels.
- Identify possible spatial overlaps.
- Generate GIS analysis outputs and visualizations.

### Blockchain Explorer and Parcel History
- View blockchain transactions.
- Inspect parcel registration and transfer history.
- Review recorded events and transaction details.

## 4. Technologies Used

| Component | Technology |
|---|---|
| Programming Language | Python |
| Dashboard | Streamlit |
| Blockchain Development | Hardhat |
| Smart Contract Language | Solidity |
| Blockchain Integration | Web3.py |
| Database | SQLite |
| Document Integrity | SHA-256 |
| OCR | Tesseract OCR, Pytesseract |
| Machine Learning | Scikit-learn, Logistic Regression |
| Data Processing | Pandas, NumPy |
| GIS | GeoPandas, Shapely, Folium |
| Visualization | Matplotlib, Seaborn |

## 5. System Architecture

GeoLand uses a combination of on-chain and off-chain components.

**On-chain components**
- Smart contract operations.
- Parcel registration and ownership-transfer records.
- Transaction history and blockchain events.
- Document hash references.

**Off-chain components**
- SQLite database.
- Full document files.
- OCR extraction results.
- Machine Learning model and analysis outputs.
- GIS datasets and visualizations.

The blockchain stores relevant transaction and verification references, while the database and file system manage supporting information.

## 6. Project Folder Structure

```text
GeoLand/
│
├── app/
│   ├── geoland_dashboard.py
│   └── pages/
│       ├── 1_Dashboard.py
│       ├── 2_Land_Registration.py
│       ├── 3_Block_Explorer.py
│       ├── 4_Parcel_History.py
│       ├── 5_Document_Verification.py
│       ├── 6_AI_Risk_Analysis.py
│       ├── 7_GIS_Analysis.py
│       └── 8_Ownership_Transfer.py
│
├── blockchain/
│   ├── contracts/
│   │   └── GeoLandRegistry.sol
│   ├── ignition/
│   │   └── modules/
│   │       └── GeoLandRegistry.ts
│   ├── artifacts/
│   │   └── contracts/
│   │       └── GeoLandRegistry.sol/
│   │           └── GeoLandRegistry.json
│   ├── scripts/
│   ├── test/
│   ├── hardhat.config.ts
│   ├── package.json
│   └── package-lock.json
│
├── src/
│   ├── blockchain/
│   ├── database/
│   ├── gis/
│   ├── ml/
│   └── preprocessing/
│
├── data/
│   ├── raw/
│   ├── processed/
│   └── sample/
│
├── models/
│   └── geoland_model.pkl
│
├── OCR/
│   ├── create_sample_document.py
│   ├── extract_document.py
│   ├── verify_document.py
│   ├── sample_documents/
│   ├── extracted_text/
│   └── verification_reports/
│
├── reports/
│   └── plots/
│
├── docs/
│
├── requirements.txt
├── check_environment.py
├── PROJECT_STRUCTURE.txt
├── README.md
└── .gitignore
```

*Note: This is the intended project structure. Some folders may contain additional scripts or supporting files.*

## 7. Installation and Setup

### Prerequisites

Install the following software:

- Python 3
- Node.js and npm
- Git
- Tesseract OCR
- Visual Studio Code (recommended)

### Step 1: Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd GeoLand
```

Replace `YOUR_GITHUB_REPOSITORY_URL` with your repository's HTTPS or SSH URL.

### Step 2: Create a Python virtual environment

```bash
python -m venv venv
```

Activate it on Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### Step 3: Install Python dependencies

```bash
pip install -r requirements.txt
```

If the dashboard reports that `pypdfium2` is missing, install it using:

```bash
pip install pypdfium2
```

### Step 4: Configure Tesseract OCR

Install Tesseract OCR and configure its executable path in the application.

Example Windows path:

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
```

Make sure the path matches the installation location on your computer.

### Step 5: Install blockchain dependencies

```bash
cd blockchain
npm install
```

## 8. Running the Project

The blockchain node and Streamlit dashboard must run in separate terminals.

### Terminal 1: Start the local blockchain

From the `blockchain` directory:

```bash
npx hardhat node
```

The local RPC endpoint is:

```text
http://127.0.0.1:8545
```

The local Hardhat network uses Chain ID `31337`.

Keep this terminal running.

### Deploy the smart contract

From the `blockchain` directory, deploy the contract to the local node:

```bash
npx hardhat ignition deploy ./ignition/modules/GeoLandRegistry.ts --network localhost
```

Use the deployed contract address in the application configuration. Ensure the contract ABI artifact is available at the path expected by the Python application.

A fresh deployment may produce a different contract address.

### Terminal 2: Start the Streamlit dashboard

Return to the project root directory:

```bash
streamlit run app/geoland_dashboard.py
```

Open the local URL displayed in the terminal, usually:

```text
http://localhost:8501
```

## 9. Demonstration Workflow

A typical GeoLand demonstration can follow this sequence:

1. Open the Streamlit dashboard.
2. Register a sample land parcel.
3. Verify the uploaded document using SHA-256.
4. Extract document text using OCR.
5. Analyse sample records using the AI risk analysis module.
6. Visualize parcel locations using GIS.
7. Initiate an ownership transfer as the seller.
8. Approve or reject the transfer as the buyer.
9. Complete or reject the transfer through registrar approval.
10. Inspect the transaction using the Blockchain Explorer and Parcel History modules.

## 10. Evaluation and Results

The academic prototype includes the following evaluation outputs:

- Machine Learning classification metrics, including accuracy, precision, recall, F1-score, ROC-AUC, and PR-AUC.
- Document-integrity comparison using original and modified sample files.
- GIS parcel-overlap analysis using illustrative sample geometries.
- Blockchain registration and ownership-transfer transaction demonstrations.

The Machine Learning model is trained on synthetic sample data. Its predictions should be treated as indicators for further human review, not definitive fraud classifications.

GIS overlap results are screening indicators and do not establish fraudulent ownership.

## 11. Limitations

- The blockchain operates on a local Hardhat development network.
- The project is not integrated with official government land-record databases.
- The prototype does not independently establish legal ownership or document authenticity.
- Machine Learning evaluation uses synthetic data and requires validation on real, representative datasets.
- GIS geometries are illustrative and are not authoritative cadastral boundaries.
- Smart contracts have not undergone a formal security audit.
- OCR accuracy depends on document quality and formatting.
- Database and blockchain consistency requires further improvement for production use.

## 12. Future Scope

- Integration with authorized government land-record services.
- Evaluation using larger and representative real-world datasets.
- Improved fraud detection models and explainability.
- Stronger identity verification and access control.
- Smart-contract security auditing.
- Improved database and blockchain synchronization.
- More accurate GIS integration with verified cadastral data.

## 13. Academic Project Disclaimer

GeoLand is developed for academic and research demonstration purposes as part of an MSc Data Science project.

The system demonstrates the possible integration of blockchain, document verification, OCR, Machine Learning, and GIS technologies for land-record screening.

It is not intended to replace official land registration authorities, legal verification procedures, or government cadastral systems.

---

**Project:** GeoLand – AI-Based Land Ownership Fraud Detection and Blockchain-Enabled Land Records  
**Programme:** MSc Data Science and Spatial Analytics
**Author:** Tanuj
