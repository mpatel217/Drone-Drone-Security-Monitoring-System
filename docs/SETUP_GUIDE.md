# 🚀 Complete Setup Guide - Run on Your Local Device

## 📋 Prerequisites Check

Before we start, make sure you have:
- ✅ **Python 3.8+** installed (preferably 3.10 or 3.11)
- ✅ **Git** (optional, but recommended)
- ✅ **Command Prompt/PowerShell** access
- ✅ **At least 2GB free space**

## 🔍 **Step 0: Verify Python Installation**

Open **Command Prompt** or **PowerShell** and run:

```bash
python --version
```

**Expected output**: `Python 3.x.x` (if not found, install Python from python.org)

```bash
pip --version
```

**Expected output**: `pip x.x.x` (should work if Python is installed)

---

## 🚀 **Method 1: Minimal Setup (Recommended for Testing)**

### **Step 1: Navigate to Your Project**

```bash
cd "C:\Users\DUBHA\OneDrive\Desktop\FLYTBASE"
```

### **Step 2: Install Only Essential Dependencies**

```bash
# Install core dependencies for mock mode
pip install pydantic python-dotenv pathlib2

# Optional: Install additional packages if you want more features
pip install pandas numpy sqlite3
```

**Note**: We're starting minimal to avoid dependency conflicts.

### **Step 3: Initialize Database**

```bash
python scripts\initialize_database.py
```

**Expected Output:**
```
📊 FLYTBASE Database Initialization
========================================
📁 Creating directory structure...
   ✅ Created: data
   ✅ Created: data/databases
   [... more directories ...]
✅ Database initialization completed successfully!
```

### **Step 4: Run the Complete System**

```bash
python execute_system.py
```

**Expected Output:**
```
🚀 FLYTBASE DRONE SECURITY AGENT - SYSTEM EXECUTION
============================================================
📦 STEP 1: CHECKING DEPENDENCIES
----------------------------------------
🐍 Python Version: 3.x.x
[... system startup sequence ...]
🎉 SUCCESS: Complete system is operational!
```

---

## 🔧 **Method 2: Full Setup (If You Want Real AI Features)**

### **Step 1: Create Virtual Environment (Recommended)**

```bash
# Navigate to project directory
cd "C:\Users\DUBHA\OneDrive\Desktop\FLYTBASE"

# Create virtual environment
python -m venv drone_env

# Activate virtual environment
drone_env\Scripts\activate

# You should see (drone_env) in your prompt
```

### **Step 2: Install Dependencies Gradually**

```bash
# Install core dependencies first
pip install pydantic python-dotenv

# Install data handling
pip install pandas numpy

# Install basic AI (optional - only if you want real models later)
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu

# Install transformers (optional)
pip install transformers
```

### **Step 3: Run System Setup**

```bash
# Initialize database
python scripts\initialize_database.py

# Run complete system
python execute_system.py
```

---

## 🛠️ **Troubleshooting Common Issues**

### **Issue 1: "python is not recognized"**

**Solution A:** Use `py` instead of `python`
```bash
py --version
py execute_system.py
```

**Solution B:** Add Python to PATH (if needed)
1. Open Windows Settings → Apps → App execution aliases
2. Turn off Python aliases
3. Add Python installation directory to PATH

### **Issue 2: "No module named 'pydantic'"**

**Solution:**
```bash
pip install pydantic python-dotenv
```

### **Issue 3: Permission Errors**

**Solution:** Run Command Prompt as Administrator or use:
```bash
pip install --user pydantic python-dotenv
```

### **Issue 4: "Cannot create directory"**

**Solution:** Ensure you're in the right directory:
```bash
# Check current directory
dir

# Navigate to correct directory
cd "C:\Users\DUBHA\OneDrive\Desktop\FLYTBASE"
```

---

## 🎯 **Quick Start Script**

I'll create a simple batch file to automate everything:
