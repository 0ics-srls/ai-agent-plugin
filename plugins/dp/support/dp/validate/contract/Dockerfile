# The data contract test, as the platform runs it at registration: datacontract-cli against the dataset, as its read-only role.
FROM python:3.12-slim
RUN pip install --no-cache-dir "datacontract-cli[postgres]==1.2.9"
COPY contract_test.py /app/contract_test.py
ENTRYPOINT ["python", "/app/contract_test.py"]
