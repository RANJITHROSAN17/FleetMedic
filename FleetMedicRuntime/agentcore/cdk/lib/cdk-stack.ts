import { AgentCoreApplication, type AgentCoreApplicationProps } from '@aws/agentcore-cdk';
import { Stack, type StackProps, aws_iam as iam } from 'aws-cdk-lib';
import { Construct } from 'constructs';

export interface AgentCoreStackProps extends StackProps {
  application: AgentCoreApplicationProps;
}

export class AgentCoreStack extends Stack {
  public readonly application: AgentCoreApplication;

  constructor(scope: Construct, id: string, props: AgentCoreStackProps) {
    super(scope, id, props);
    this.application = new AgentCoreApplication(this, 'Application', props.application);

    const runtime = this.application.runtime('agent');

    runtime.role.addToPrincipalPolicy(new iam.PolicyStatement({
      sid: 'DenyOtherModels',
      effect: iam.Effect.DENY,
      actions: [
        'bedrock:InvokeModel',
        'bedrock:InvokeModelWithResponseStream',
        'bedrock:CountTokens',
      ],
      notResources: [
        'arn:aws:bedrock:ap-southeast-2::foundation-model/amazon.nova-lite-v1:0',
      ],
    }));

    runtime.role.addToPrincipalPolicy(new iam.PolicyStatement({
      sid: 'DenyConfigurationBundles',
      effect: iam.Effect.DENY,
      actions: ['bedrock-agentcore:*ConfigurationBundle*'],
      resources: ['*'],
    }));
  }
}
