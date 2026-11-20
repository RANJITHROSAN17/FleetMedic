"""Minimal foundation only: no public API, Runtime, Memory, Identity, Gateway, or deployment of application."""
import aws_cdk as cdk
from aws_cdk import aws_logs as logs, RemovalPolicy
from constructs import Construct
class Foundation(cdk.Stack):
 def __init__(self,scope:Construct,id:str,**kwargs):
  super().__init__(scope,id,**kwargs)
  logs.LogGroup(self,'FleetMedicLogs',retention=logs.RetentionDays.ONE_WEEK,removal_policy=RemovalPolicy.RETAIN)
app=cdk.App()
Foundation(app,'FleetMedicFoundation',env=cdk.Environment(region='ap-southeast-2'))
app.synth()
