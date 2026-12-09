
const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  "http://127.0.0.1:8001";

// Common API request handler
async function apiRequest(endpoint) {
  let response;

  try {
    response = await fetch(`${API_BASE_URL}${endpoint}`);
  } catch {
    throw new Error(
      "Cannot connect to WiFi Sentinel backend. Check whether FastAPI is running on port 8001."
    );
  }

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));

    throw new Error(
      error.detail || `API request failed: ${response.status}`
    );
  }

  return response.json();
}

// Check backend health
export async function checkHealth() {
  return apiRequest("/api/health");
}

// Check database connection
export async function checkDatabase() {
  return apiRequest("/api/db-check");
}

// Scan nearby Wi-Fi networks
export async function scanNetworks() {
  return apiRequest("/api/wifi/networks");
}
