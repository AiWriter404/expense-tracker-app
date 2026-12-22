import streamlit as st
import pandas as pd
from datetime import date

st.set_page_config(page_title="Expense Tracker", layout="wide")

st.title("💰 Expense Tracker")
st.write("Add your daily expenses and see where your money goes.")

if "expenses" not in st.session_state:
    st.session_state.expenses = []

with st.form("expense_form"):
    col1, col2, col3 = st.columns(3)
    expense_date = col1.date_input("Date", value=date.today())
    category = col2.selectbox(
        "Category",
        ["Food", "Transport", "Shopping", "Bills", "Health", "Entertainment", "Other"]
    )
    amount = col3.number_input("Amount (PKR)", min_value=0, step=50)

    note = st.text_input("Note", placeholder="Example: Lunch, Petrol, Mobile recharge")
    submitted = st.form_submit_button("Add Expense")

if submitted and amount > 0:
    st.session_state.expenses.append({
        "Date": expense_date,
        "Category": category,
        "Amount": amount,
        "Note": note
    })
    st.success("Expense added successfully.")
if st.session_state.expenses:
    df = pd.DataFrame(st.session_state.expenses)

    st.subheader("Your Expenses")
    st.dataframe(df, use_container_width=True)

        total = df["Amount"].sum()
    top_category = df.groupby("Category")["Amount"].sum().idxmax()

    col1, col2, col3 = st.columns(3)
    col1.metric("Total Spending", "PKR " + format(total, ",.0f"))
    col2.metric("Total Entries", len(df))
    col3.metric("Top Category", top_category)

    st.subheader("Spending by Category")
    category_data = df.groupby("Category")["Amount"].sum().sort_values(ascending=False)
    st.bar_chart(category_data)

    st.subheader("Category Summary")
    summary = category_data.reset_index()
    summary.columns = ["Category", "Total Amount"]
    st.dataframe(summary, use_container_width=True)

    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download Expenses CSV",
        csv,
        "my_expenses.csv",
        "text/csv"
    )
else:
    st.info("No expenses added yet. Add your first expense above.")
