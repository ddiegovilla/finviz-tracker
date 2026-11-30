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
