"""AgentCore Runtime entry point: diagnosis only, no tools or mutation access."""
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from engine.agents import diagnose
app = BedrockAgentCoreApp()
@app.entrypoint
def invoke(payload):
    # Public/synthetic input only. Do not pass confidential tenant evidence without auth.
    if not isinstance(payload,dict) or not isinstance(payload.get('incident'),dict):
        return {'error':'incident object required'}
    return {'diagnosis':diagnose(payload['incident']),'mode':'simulation','advisory_only':True}
if __name__=='__main__': app.run()
