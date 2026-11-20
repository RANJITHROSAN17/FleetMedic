"""Explicit, fail-closed AgentCore adapter. Only synthetic incidents are permitted."""
import json
import uuid

class RuntimeErrorSafe(Exception):
    """Non-sensitive error to display to local callers."""


def diagnose_runtime(incident, runtime_arn, region='ap-southeast-2', client=None):
    if not isinstance(incident,dict) or incident.get('simulated') is not True:
        raise RuntimeErrorSafe('Only synthetic incidents may be sent to the Runtime')
    if not runtime_arn or not runtime_arn.startswith('arn:'):
        raise RuntimeErrorSafe('AgentCore Runtime ARN not configured')
    payload=json.dumps({'incident':incident},separators=(',',':')).encode()
    if len(payload)>65536: raise RuntimeErrorSafe('Incident evidence exceeds 64 KiB')
    if client is None:
        import boto3
        client=boto3.client('bedrock-agentcore',region_name=region)
    try:
        result=client.invoke_agent_runtime(agentRuntimeArn=runtime_arn,
            runtimeSessionId=str(uuid.uuid4()),qualifier='DEFAULT',
            contentType='application/json',accept='application/json',payload=payload)
        data=result['response'].read(262145)
        if len(data)>262144: raise ValueError('response too large')
        body=json.loads(data.decode('utf-8'))
        if not isinstance(body,dict) or not isinstance(body.get('diagnosis'),str) or body.get('advisory_only') is not True:
            raise ValueError('unexpected response')
        return {'diagnosis':body['diagnosis'],'source':'AgentCore Runtime + Strands + Bedrock','simulated_evidence':True,'advisory_only':True}
    except Exception as exc:
        raise RuntimeErrorSafe('AgentCore diagnosis unavailable; check protected server logs and AWS configuration') from exc
