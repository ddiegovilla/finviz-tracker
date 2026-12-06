const test = require('node:test');
const assert = require('node:assert/strict');
const deploy = require('../scripts/deploy_pages.cjs');

function fixture(statuses) {
  const requests = [], outputs = {};
  return {
    requests, outputs,
    github: { async request(route, data) {
      requests.push({ route, data });
      if (route.startsWith('POST ')) return { data: { id: 'deployment-1', page_url: 'https://example.test/' } };
      return { data: { status: statuses.shift() } };
    } },
    context: { repo: { owner: 'owner', repo: 'repo' }, sha: 'verified-commit' },
    core: { getIDToken: async () => 'test-oidc', setSecret() {}, info() {}, setOutput: (key, value) => { outputs[key] = value; } },
    artifactId: '12345', sleep: async () => {},
  };
}

test('deploys the uploaded ID without consulting the inconsistent artifact listing', async () => {
  const f = fixture(['queued', 'succeed']);
  await deploy(f);
  assert.equal(f.requests[0].data.artifact_id, 12345);
  assert.equal(f.requests[0].data.pages_build_version, 'verified-commit');
  assert.equal(f.outputs.page_url, 'https://example.test/');
  assert.equal(f.requests.length, 3);
});

test('does not report a failed deployment as published', async () => {
  const f = fixture(['deployment_content_failed']);
  await assert.rejects(deploy(f), /deployment_content_failed/);
  assert.equal(f.outputs.page_url, undefined);
});

test('recovers transient Pages failure by republishing the same verified artifact', async () => {
  const f = fixture(['deployment_failed', 'queued', 'succeed']);
  await deploy(f);
  const posts = f.requests.filter(r => r.route.startsWith('POST '));
  assert.equal(posts.length, 2);
  assert.ok(posts.every(r => r.data.artifact_id === 12345));
  assert.equal(f.outputs.page_url, 'https://example.test/');
});

test('stops after three transient Pages failures without claiming success', async () => {
  const f = fixture(['deployment_failed', 'deployment_lost', 'deployment_failed']);
  await assert.rejects(deploy(f), /deployment_failed/);
  assert.equal(f.requests.filter(r => r.route.startsWith('POST ')).length, 3);
  assert.equal(f.outputs.page_url, undefined);
});
