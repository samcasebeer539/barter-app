// Removes the partner, and the test account if it's still there.
if (output.partnerId) {
  http.post(`${API}/e2e/cleanup`, {
    headers: { 'Content-Type': 'application/json', 'X-E2E-Token': TOKEN },
    body: JSON.stringify({ partnerId: output.partnerId, testerEmail: output.email }),
  });
}
