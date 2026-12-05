'use strict';

const { logs, metrics, SeverityNumber, trace, SpanStatusCode } = require('@opentelemetry/api');
const { getNodeAutoInstrumentations } = require('@opentelemetry/auto-instrumentations-node');
const { OTLPLogExporter } = require('@opentelemetry/exporter-logs-otlp-proto');
const { OTLPMetricExporter } = require('@opentelemetry/exporter-metrics-otlp-proto');
const { OTLPTraceExporter } = require('@opentelemetry/exporter-trace-otlp-proto');
const { resourceFromAttributes } = require('@opentelemetry/resources');
const { SimpleLogRecordProcessor } = require('@opentelemetry/sdk-logs');
const { PeriodicExportingMetricReader } = require('@opentelemetry/sdk-metrics');
const { NodeSDK } = require('@opentelemetry/sdk-node');
const {
  ATTR_DEPLOYMENT_ENVIRONMENT_NAME,
  ATTR_SERVICE_NAME,
  ATTR_SERVICE_VERSION,
} = require('@opentelemetry/semantic-conventions');

const serviceName = process.env.OTEL_SERVICE_NAME || 'demoshop-api';
const deploymentEnvironment = process.env.DEPLOYMENT_ENVIRONMENT || 'development';
const apiKey = process.env.PROHORI_API_KEY || '';
const sdkDisabled = String(process.env.OTEL_SDK_DISABLED || '').toLowerCase() === 'true';
const baseEndpoint = (
  process.env.PROHORI_OTLP_ENDPOINT ||
  process.env.OTEL_EXPORTER_OTLP_ENDPOINT ||
  'http://localhost:8000'
)
  .replace(/\/+$/, '')
  .replace(/\/v1\/(?:metrics|logs|traces)$/i, '');
const exportInterval = Math.max(1000, Number.parseInt(process.env.OTEL_METRIC_EXPORT_INTERVAL || '5000', 10));

let sdk = null;

if (!sdkDisabled && apiKey) {
  const headers = { Authorization: `Bearer ${apiKey}` };
  const resource = resourceFromAttributes({
    [ATTR_SERVICE_NAME]: serviceName,
    [ATTR_SERVICE_VERSION]: '1.0.0',
    [ATTR_DEPLOYMENT_ENVIRONMENT_NAME]: deploymentEnvironment,
    'service.namespace': 'kolapata-merchant',
  });

  sdk = new NodeSDK({
    resource,
    traceExporter: new OTLPTraceExporter({ url: `${baseEndpoint}/v1/traces`, headers }),
    metricReaders: [
      new PeriodicExportingMetricReader({
        exporter: new OTLPMetricExporter({ url: `${baseEndpoint}/v1/metrics`, headers }),
        exportIntervalMillis: exportInterval,
      }),
    ],
    logRecordProcessors: [
      new SimpleLogRecordProcessor({
        exporter: new OTLPLogExporter({ url: `${baseEndpoint}/v1/logs`, headers }),
      }),
    ],
    instrumentations: [
      getNodeAutoInstrumentations({
        '@opentelemetry/instrumentation-fs': { enabled: false },
      }),
    ],
  });
  sdk.start();
} else if (!sdkDisabled) {
  process.stderr.write(
    'DemoShop telemetry is disabled: set PROHORI_API_KEY to a project ingestion key.\n',
  );
}

const meter = metrics.getMeter('prohori-example-demoshop', '1.0.0');
const tracer = trace.getTracer('prohori-example-demoshop', '1.0.0');
const logger = logs.getLogger('prohori-example-demoshop', '1.0.0');

const checkoutCounter = meter.createCounter('demoshop.checkout.requests', {
  description: 'DemoShop checkout requests by bounded outcome',
  unit: '{request}',
});
const checkoutDuration = meter.createHistogram('demoshop.checkout.duration', {
  description: 'DemoShop checkout request duration',
  unit: 'ms',
});
const cartCounter = meter.createCounter('demoshop.cart.updates', {
  description: 'DemoShop cart mutations',
  unit: '{update}',
});

function activeTraceContext() {
  const span = trace.getActiveSpan();
  if (!span) return {};
  const context = span.spanContext();
  return { traceId: context.traceId, spanId: context.spanId };
}

function emitLog(severityNumber, severityText, body, attributes = {}) {
  logger.emit({
    severityNumber,
    severityText,
    body,
    attributes: { ...attributes, ...activeTraceContext() },
  });
}

async function shutdownTelemetry() {
  if (sdk) await sdk.shutdown();
}

module.exports = {
  SeverityNumber,
  SpanStatusCode,
  cartCounter,
  checkoutCounter,
  checkoutDuration,
  emitLog,
  logger,
  shutdownTelemetry,
  tracer,
};
