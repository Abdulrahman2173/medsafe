// API address. Served by the backend at /counter/, it uses the same origin. Edit for other deployments. No secrets here.
window.MEDSAFE_CONFIG = { apiBase: (location.protocol === "file:" || location.port === "8099") ? "http://localhost:8000" : location.origin };
