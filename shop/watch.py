"""
Logs, metrics and traces for both services, sent to the watch container. Does nothing unless WATCH_URL is set.

A trace is the story of one request: a tree of timed steps ("spans") that share one trace id, across services.
Every log line written during a request carries the same trace id, so either one leads to the other.
"""
import logging
import os
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.logging.handler import LoggingHandler
from opentelemetry.instrumentation.psycopg import PsycopgInstrumentor
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

METRICS_EVERY = 5000  # milliseconds


def start(app, name, version):
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(name)s: %(message)s')
    logging.getLogger('httpx').setLevel(logging.WARNING)  # it logs every call, and the traces already show them
    url = os.environ.get('WATCH_URL')
    if not url:
        return
    who = Resource.create({'service.name': name, 'service.version': version})

    # everything is sent in batches from a background thread, so customers never wait for it
    traces = TracerProvider(resource=who)
    traces.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=f'{url}/v1/traces')))
    metrics = MeterProvider([PeriodicExportingMetricReader(
        OTLPMetricExporter(endpoint=f'{url}/v1/metrics'), export_interval_millis=METRICS_EVERY)], resource=who)
    logs = LoggerProvider(resource=who)
    logs.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter(endpoint=f'{url}/v1/logs')))
    handler = LoggingHandler(level=logging.INFO, logger_provider=logs)
    logging.getLogger().addHandler(handler)
    logging.getLogger('uvicorn').addHandler(handler)  # crashes are logged by the web server, which keeps its own logger
    logging.getLogger(name).info('%s %s started', name, version)

    # time every request in, every call to the other service, and every database query
    FastAPIInstrumentor.instrument_app(app, tracer_provider=traces, meter_provider=metrics,
                                       excluded_urls='health', exclude_spans=['receive', 'send'])
    HTTPXClientInstrumentor().instrument(tracer_provider=traces, meter_provider=metrics)
    PsycopgInstrumentor().instrument(tracer_provider=traces)
