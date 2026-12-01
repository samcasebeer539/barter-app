// Makes this run's partner (two posts) and the test account's email.
const res = http.post(`${API}/e2e/partner`, {
	headers: { 'Content-Type': 'application/json', 'X-E2E-Token': TOKEN },
	body: JSON.stringify({}),
});
if (res.status !== 201) throw new Error(`Couldn't make the partner (${res.status}): ${res.body}`);
const partner = json(res.body);
output.partnerId = partner.partnerId;
output.partnerName = partner.firstName;
output.lamp = partner.posts[0].title;
output.lampId = partner.posts[0].id;
output.guitar = partner.posts[1].title;
output.guitarId = partner.posts[1].id;
output.email = `e2e+${Date.now().toString(36)}@example.com`;
output.password = 'e2e-Passw0rd!';
