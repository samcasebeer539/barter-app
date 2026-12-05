// Marks the test account's email verified, standing in for tapping the
// link in the verification email.
const res = http.post(`${API}/e2e/verify`, {
	headers: { 'Content-Type': 'application/json', 'X-E2E-Token': TOKEN },
	body: JSON.stringify({ email: output.email }),
});
if (res.status !== 200) throw new Error(`Couldn't verify the test account (${res.status}): ${res.body}`);
