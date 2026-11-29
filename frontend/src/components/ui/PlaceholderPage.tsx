import { PageHeader } from './PageHeader';
import { Card } from './Card';
import { EmptyState } from './EmptyState';

interface PlaceholderPageProps {
  title: string;
  description: string;
}

export function PlaceholderPage({ title, description }: PlaceholderPageProps) {
  return (
    <div>
      <PageHeader title={title} description={description} />
      <Card>
        <EmptyState
          title="Coming in a later phase"
          description="This section will be connected to live SmartFleet data in the next implementation phase."
        />
      </Card>
    </div>
  );
}