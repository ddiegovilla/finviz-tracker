// Use the uploaded artifact ID directly; the artifact listing service can lag.
module.exports = async function deploy({ github, context, core, artifactId, sleep = ms => new Promise(resolve => setTimeout(resolve, ms)) }) {
  if (!/^\d+$/.test(String(artifactId))) throw new Error("Missing uploaded Pages artifact ID");
  const oidcToken = await core.getIDToken();
  core.setSecret(oidcToken);
  // Retry transient Pages deployment failures using the same verified artifact.
  for (let deploymentAttempt = 0; deploymentAttempt < 3; deploymentAttempt++) {
    const { data: deployment } = await github.request("POST /repos/{owner}/{repo}/pages/deployments", {
      ...context.repo,
      artifact_id: Number(artifactId),
      pages_build_version: context.sha,
      oidc_token: oidcToken,
    });
    const deploymentId = deployment.id || deployment.status_url?.split("/").pop();
    if (!deploymentId) throw new Error("Pages did not return a deployment ID");
    core.info(`Created Pages deployment ${deploymentId}`);
    const terminalFailures = new Set(["deployment_failed", "deployment_content_failed", "deployment_cancelled", "deployment_lost"]);
    for (let attempt = 0; attempt < 120; attempt++) {
      const { data } = await github.request("GET /repos/{owner}/{repo}/pages/deployments/{deployment_id}", {
        ...context.repo, deployment_id: deploymentId,
      });
      if (data.status === "succeed") {
        core.setOutput("page_url", deployment.page_url);
        core.info(`Published ${deployment.page_url}`);
        return;
      }
      if (terminalFailures.has(data.status)) {
        if (["deployment_failed", "deployment_lost"].includes(data.status) && deploymentAttempt < 2) {
          core.info(`Pages returned ${data.status}; retrying the verified artifact`);
          await sleep(15000);
          break;
        }
        throw new Error(`Pages deployment failed: ${data.status}`);
      }
      await sleep(5000);
      if (attempt === 119) throw new Error(`Timed out waiting for Pages deployment ${deploymentId}`);
    }
  }
};
