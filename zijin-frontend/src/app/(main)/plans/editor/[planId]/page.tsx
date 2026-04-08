import PlanEditorClient from '../PlanEditorClient';

interface PlanEditorPageProps {
  params: {
    planId: string;
  };
}

export default function ExistingPlanEditorPage({ params }: PlanEditorPageProps) {
  return <PlanEditorClient mode="edit" planId={params.planId} />;
}
