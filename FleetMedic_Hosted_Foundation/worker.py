"""SQS worker for synthetic diagnosis. No AWS mutations outside job state."""
import json,os
from handler import invoke_runtime
from jobs import Jobs

def process(records, jobs, runtime, arn):
 failures=[]
 for record in records:
  message_id=record['messageId']
  try:
   msg=json.loads(record['body']);pk=msg['pk'];job=msg['job_id']
   if not isinstance(pk,str) or not pk.startswith('subject#') or not isinstance(job,str) or len(job)!=32: raise ValueError('invalid message')
   incident=jobs.claim(pk,job)
   if incident is None:continue
   try:
    diagnosis=invoke_runtime(runtime,arn,incident)
    jobs.finish(pk,job,'COMPLETE',diagnosis=diagnosis)
   except Exception:
    jobs.finish(pk,job,'FAILED',error='Diagnosis unavailable. Try again.')
  except Exception:failures.append({'itemIdentifier':message_id})
 return {'batchItemFailures':failures}

def lambda_handler(event,context):
 import boto3
 jobs=Jobs(boto3.client('dynamodb'),os.environ['FLEETMEDIC_JOBS_TABLE'],None,None)
 return process(event['Records'],jobs,boto3.client('bedrock-agentcore'),os.environ['FLEETMEDIC_RUNTIME_ARN'])
