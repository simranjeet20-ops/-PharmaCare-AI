# PharmaCare AI — Ready-to-run Django project

## Included features
- Django authentication (login/logout)
- Pharmacy dashboard
- Medicine add, edit, delete and search
- Stock and expiry status indicators
- Billing that reduces medicine stock
- Sales history
- Demand estimate using 30-day recorded sales and a 14-day coverage target
- Custom responsive CSS (no JavaScript, no Bootstrap, no Scikit-learn)

## 1. Requirements
- Python 3.10+
- VS Code (recommended)
- Internet connection for installing Python packages

## 2. Windows setup (PowerShell)
Open PowerShell in this folder:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py makemigrations pharmacy
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

If PowerShell blocks activation:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

Open http://127.0.0.1:8000/ and sign in with the superuser account you created.

## 3. MySQL configuration (optional switch)
The project defaults to SQLite so it can start immediately without MySQL setup.
To use MySQL, first create a database:
```sql
CREATE DATABASE pharmacare_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```
Install a working MySQL client build for your Python version (`mysqlclient`), then set these PowerShell environment variables before running Django:
```powershell
$env:DB_ENGINE="mysql"
$env:DB_NAME="pharmacare_db"
$env:DB_USER="root"
$env:DB_PASSWORD="YOUR_MYSQL_PASSWORD"
$env:DB_HOST="127.0.0.1"
$env:DB_PORT="3306"
python manage.py migrate
python manage.py runserver
```
If `mysqlclient` installation fails on Windows, use the SQLite default for the demo or ask for help configuring a compatible MySQL driver.

## 4. Important notes
- The AI Forecast page is a simple, explainable statistical estimate using recorded sales. It is not a trained machine-learning model.
- It needs recorded sales history to produce meaningful estimates.
- This is an academic demo, not a production pharmacy system. Real pharmacy use requires regulatory, privacy, prescription and pharmacist-verification controls.
- Billing currently supports one medicine per invoice in this starter build. It can be extended to a multi-item cart.
- Expired stock is visibly flagged; do not sell expired medicines.
