import AgentEditorClient from '../AgentEditorClient';

interface AgentEditorPageProps {
  params: { agentId: string };
}

export default function AgentEditorPage({ params }: AgentEditorPageProps) {
  return <AgentEditorClient mode="edit" agentId={params.agentId} />;
}
