# GPRD
Geological Petrographic Reference Database 
# GPRD - Geological Petrographic Reference Database

**Author:** Smaine Chellat  
**ORCID:** [0000-0003-4103-0436](https://orcid.org/0000-0003-4103-0436)  
**Affiliation:** University Constantine 1, Geological Department, Algeria  

## Overview

**GPRD** is a comprehensive desktop application designed for geologists, sedimentologists, and petrographers. It provides an integrated environment for managing geological projects, analyzing petrographic images, classifying rock samples, interpreting depositional environments, and generating professional stratigraphic reports.

The application bridges the gap between raw field data and final scientific reporting by strictly separating field observations from descriptive inferences and sequence-stratigraphic hypotheses.

## Key Features

- **Dashboard & Project Management:** Overview of registered projects, samples, images, and references.
- **Petrographic Image Manager:** Import and manage paired PPL/XPL image sets. Features built-in tools for scale calibration, grain size measurement, and exporting images with scale bars.
- **Reference Library:** Import PDFs, HTML files, and URLs. Automatically extract text, search across your library, and extract figures for comparison. The system distinguishes between directly consulted sources and secondary citations.
- **Petrographic Analysis:** Multi-scheme rock classification (Folk, Dott, Dunham, Embry & Klovan, Schmid). Auto-fill compositional data, calculate modal mineralogy, and promote final classifications to sample records.
- **Depositional Environment:** Heuristic-based environment interpretation linked to diagnostic evidence and bibliographic references.
- **Stratigraphic Analysis:** Build measured sections, position samples stratigraphically, and visualize vertical trends. Generates publication-ready stratigraphic logs with sequence stratigraphy and relative sea-level curves.
- **Report Generator:** Automatically generates comprehensive, academic-style Word (`.docx`) reports featuring narrative text, images, tables, and formatted bibliography.

## Technology Stack

- **Language:** Python 3.12+
- **GUI Framework:** PySide6 (Qt for Python)
- **Database:** SQLite with SQLAlchemy (ORM)
- **Data Visualization:** Matplotlib
- **Image Processing:** OpenCV & Pillow
- **Document Generation:** python-docx

## Installation & Setup

To run the application from source, follow these steps:

1. **Clone or download** the repository to your local machine.
2. **Open a terminal** in the project directory.
3. **Create a virtual environment:**
   ```bash
   python -m venv .venv
