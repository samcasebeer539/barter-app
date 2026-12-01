// The partner answers the test account's question.
const res = http.post(`${API}/e2e/answer`, {
  headers: { 'Content-Type': 'application/json', 'X-E2E-Token': TOKEN },
  body: JSON.stringify({ partnerId: output.partnerId }),
});
if (res.status !== 200 || json(res.body).answered < 1) throw new Error(`Nothing answered: ${res.body}`);
