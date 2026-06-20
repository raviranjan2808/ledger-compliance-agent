FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python -m ledger.finance_store           # seed synthetic DB at build time
ENTRYPOINT ["python", "-m", "ledger.cli"]
CMD ["sample_items/invoice_duplicate.json"]
