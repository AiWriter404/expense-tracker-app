import json
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Expense Tracker", layout="wide")

EXPENSE_FILE = Path("expenses.csv")
INCOME_FILE = Path("income.csv")
BUDGET_FILE = Path("budgets.json")
CATEGORIES = ["Food", "Transport", "Shopping", "Bills", "Health", "Entertainment",
              "Sarim", "Hina", "Umar", "Petrol", "Dry Fruits", "Fruits", "Roti", "Grocery", "Cylinder",
              "Donation", "Shadi", "Guests", "Sabzi", "Other"]
SOURCES = ["Salary", "Freelance", "Business", "Gift", "Other"]
EXPENSE_COLS = ["Date", "Category", "Amount", "Note"]
INCOME_COLS = ["Date", "Source", "Amount"]


# ---------- Data save / load ----------
BUDGET_COLS = ["Category", "Limit"]


def use_sheets():
    try:
        return "gcp_service_account" in st.secrets and "sheet_url" in st.secrets
    except FileNotFoundError:
        return False


@st.cache_resource
def open_spreadsheet():
    import gspread

    client = gspread.service_account_from_dict(dict(st.secrets["gcp_service_account"]))
    return client.open_by_url(st.secrets["sheet_url"])


def worksheet(name, columns):
    book = open_spreadsheet()
    if name not in [ws.title for ws in book.worksheets()]:
        book.add_worksheet(title=name, rows=1, cols=len(columns)).append_row(columns)
    return book.worksheet(name)


@st.cache_data(ttl=60)
def read_sheet(name, columns):
    values = worksheet(name, columns).get_all_values()
    return pd.DataFrame(values[1:], columns=columns)


def load_table(path, columns):
    if use_sheets():
        df = read_sheet(path.stem.title(), columns)
    elif path.exists():
        df = pd.read_csv(path, keep_default_na=False)
    else:
        df = pd.DataFrame(columns=columns)
    df["Date"] = pd.to_datetime(df["Date"]).dt.date
    df["Amount"] = pd.to_numeric(df["Amount"])
    return df


def save_table(df, path):
    if not use_sheets():
        df.to_csv(path, index=False)
        return
    columns = list(df.columns)
    ws = worksheet(path.stem.title(), columns)
    values = [columns] + df.astype({"Date": str}).astype(object).values.tolist()
    ws.resize(rows=max(len(values), ws.row_count))
    ws.update(values)
    ws.resize(rows=len(values))  # remove deleted rows
    read_sheet.clear()


def add_row(df, row, path):
    if use_sheets():
        row = {**row, "Date": str(row["Date"])}
        worksheet(path.stem.title(), list(df.columns)).append_row(list(row.values()))
        read_sheet.clear()
        return
    new = pd.DataFrame([row])
    df = new if df.empty else pd.concat([df, new], ignore_index=True)
    save_table(df, path)


def load_budgets():
    if use_sheets():
        df = read_sheet("Budgets", BUDGET_COLS)
        return {cat: float(limit) for cat, limit in zip(df["Category"], df["Limit"])}
    if BUDGET_FILE.exists():
        return json.loads(BUDGET_FILE.read_text())
    return {}


def save_budgets(budgets):
    if not use_sheets():
        BUDGET_FILE.write_text(json.dumps(budgets))
        return
    ws = worksheet("Budgets", BUDGET_COLS)
    values = [BUDGET_COLS] + [[cat, limit] for cat, limit in budgets.items()]
    ws.resize(rows=max(len(values), ws.row_count))
    ws.update(values)
    read_sheet.clear()


def pkr(value):
    return f"PKR {value:,.0f}"


def in_month(df, month):
    return df[df["Date"].map(lambda d: d.strftime("%Y-%m")) == month]


expenses = load_table(EXPENSE_FILE, EXPENSE_COLS)
income = load_table(INCOME_FILE, INCOME_COLS)
budgets = load_budgets()

# Names typed under "Other" become normal categories
for name in list(expenses["Category"]) + list(budgets):
    if name and name not in CATEGORIES:
        CATEGORIES.insert(-1, name)

# ---------- Sidebar ----------
st.sidebar.title("💰 Expense Tracker")
page = st.sidebar.radio(
    "Section",
    ["Dashboard", "Add Expense", "Budget", "Income & Savings", "Reports", "History"],
)
months = {date.today().strftime("%Y-%m")}
for table in (expenses, income):
    months.update(d.strftime("%Y-%m") for d in table["Date"])
month = st.sidebar.selectbox("Month", sorted(months, reverse=True))

month_exp = in_month(expenses, month)
month_inc = in_month(income, month)
spent_by_cat = month_exp.groupby("Category")["Amount"].sum()

st.sidebar.caption("Storage: " + ("Google Sheets" if use_sheets() else "Local CSV files"))

st.title(page)

# ---------- Dashboard ----------
if page == "Dashboard":
    total_spent = month_exp["Amount"].sum()
    total_income = month_inc["Amount"].sum()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Income", pkr(total_income))
    c2.metric("Spending", pkr(total_spent))
    c3.metric("Savings", pkr(total_income - total_spent))
    c4.metric("Top Category", spent_by_cat.idxmax() if not spent_by_cat.empty else "-")

    if month_exp.empty:
        st.info("No expenses for this month yet. Use 'Add Expense'.")
    else:
        st.subheader("Spending by Category")
        st.bar_chart(spent_by_cat)
        st.subheader("Daily Spending")
        st.line_chart(month_exp.groupby("Date")["Amount"].sum())

# ---------- Add Expense ----------
elif page == "Add Expense":
    # Category is outside the form so the item box appears as soon as "Other" is chosen
    category = st.selectbox("Category", CATEGORIES)
    with st.form("expense_form", clear_on_submit=True):
        other_name = ""
        if category == "Other":
            other_name = st.text_input("Item name", placeholder="Example: Milk, School Fee")
        c1, c2 = st.columns(2)
        expense_date = c1.date_input("Date", value=date.today())
        amount = c2.number_input("Amount (PKR)", min_value=0, step=50)
        note = st.text_input("Note", placeholder="Example: Lunch, Petrol, Mobile recharge")
        submitted = st.form_submit_button("Add Expense")
    if submitted:
        if category == "Other" and other_name.strip():
            typed = other_name.strip()
            # "milk" and "Milk" are the same category
            category = next((c for c in CATEGORIES if c.lower() == typed.lower()), typed)
        if amount > 0:
            add_row(expenses, {"Date": expense_date, "Category": category,
                               "Amount": amount, "Note": note}, EXPENSE_FILE)
            st.session_state.message = "Expense added successfully."
            st.rerun()
        else:
            st.warning("Amount must be greater than 0.")

# ---------- Budget ----------
elif page == "Budget":
    st.write("Set a monthly limit for each category (0 = no limit).")
    with st.form("budget_form"):
        cols = st.columns(4)
        new_budgets = {
            cat: cols[i % 4].number_input(cat, min_value=0, step=500, value=int(budgets.get(cat, 0)))
            for i, cat in enumerate(CATEGORIES)
        }
        if st.form_submit_button("Save Budget"):
            save_budgets(new_budgets)
            st.session_state.message = "Budget saved."
            st.rerun()

    st.subheader(f"Progress for {month}")
    for cat, limit in budgets.items():
        if limit <= 0:
            continue
        spent = spent_by_cat.get(cat, 0)
        st.write(f"**{cat}**: {pkr(spent)} of {pkr(limit)}")
        st.progress(min(float(spent / limit), 1.0))
        if spent > limit:
            st.error(f"{cat} is over budget by {pkr(spent - limit)}")
        elif spent >= 0.8 * limit:
            st.warning(f"{cat} has used {spent / limit:.0%} of its budget")

# ---------- Income & Savings ----------
elif page == "Income & Savings":
    with st.form("income_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        income_date = c1.date_input("Date", value=date.today())
        source = c2.selectbox("Source", SOURCES)
        amount = c3.number_input("Amount (PKR)", min_value=0, step=500)
        submitted = st.form_submit_button("Add Income")
    if submitted:
        if amount > 0:
            add_row(income, {"Date": income_date, "Source": source, "Amount": amount}, INCOME_FILE)
            st.session_state.message = "Income added successfully."
            st.rerun()
        else:
            st.warning("Amount must be greater than 0.")

    c1, c2 = st.columns(2)
    c1.metric("Income this month", pkr(month_inc["Amount"].sum()))
    c2.metric("Savings this month", pkr(month_inc["Amount"].sum() - month_exp["Amount"].sum()))
    st.dataframe(month_inc, width="stretch", hide_index=True)

# ---------- Reports ----------
elif page == "Reports":
    if expenses.empty and income.empty:
        st.info("No data yet.")
    else:
        monthly = pd.DataFrame({
            name: table.groupby(table["Date"].map(lambda d: d.strftime("%Y-%m")))["Amount"].sum()
            for name, table in (("Income", income), ("Spending", expenses))
        }).fillna(0).sort_index()
        monthly["Savings"] = monthly["Income"] - monthly["Spending"]
        st.subheader("Month by Month")
        st.line_chart(monthly[["Income", "Spending"]])
        st.dataframe(monthly, width="stretch")

        st.subheader(f"Category Summary for {month}")
        summary = spent_by_cat.sort_values(ascending=False).reset_index()
        summary.columns = ["Category", "Total Amount"]
        st.dataframe(summary, width="stretch", hide_index=True)

# ---------- History (search, edit, delete) ----------
elif page == "History":
    st.write("Edit any cell, or select a row and delete it. Then press Save Changes.")
    edited = st.data_editor(
        expenses,
        num_rows="dynamic",
        width="stretch",
        hide_index=True,
        key="editor",
        column_config={
            "Date": st.column_config.DateColumn(required=True),
            "Category": st.column_config.SelectboxColumn(options=CATEGORIES, required=True),
            "Amount": st.column_config.NumberColumn(min_value=1, required=True),
            "Note": st.column_config.TextColumn(default=""),
        },
    )
    if st.button("Save Changes"):
        save_table(edited.dropna(subset=["Date", "Category", "Amount"]).fillna({"Note": ""}), EXPENSE_FILE)
        del st.session_state["editor"]
        st.session_state.message = "Changes saved."
        st.rerun()

    st.download_button("Download Expenses CSV", expenses.to_csv(index=False).encode("utf-8"),
                       "my_expenses.csv", "text/csv")

if "message" in st.session_state:
    st.success(st.session_state.pop("message"))
