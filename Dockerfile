# Throwaway sandbox for the benchmark loop (the brief: never run the loop on a machine with real company credentials)
FROM python:3.15-slim
RUN pip install --no-cache-dir requests==2.34.2
WORKDIR /bench
COPY bench ./bench
COPY ground_truth ./ground_truth
COPY run.py harness/t5_reference.py ./
RUN mkdir -p harness && mv t5_reference.py harness/
ENTRYPOINT ["python", "run.py"]
