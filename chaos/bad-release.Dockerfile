# A broken release: wrong catalog address, while /health still passes
FROM storm-breaker-storefront:v1
USER root
RUN sed -i 's|http://catalog:8000|http://catalog:9999|' app.py
USER 1000
