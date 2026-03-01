import React from 'react';
import { Section } from '@/components/layout';
import { Button, Input, Badge, Avatar, Card, CardHeader, CardTitle, CardContent, Spinner, Textarea } from '@/components/ui';
import { SearchIcon, PlusIcon, CheckIcon } from '@/components/icons';

export const ComponentShowcase: React.FC = () => {
  return (
    <Section id="components" spacing="lg" background="white">
      <div className="text-center mb-12">
        <h2 className="text-3xl sm:text-4xl font-bold text-gray-900 mb-4">
          Beautiful components out of the box
        </h2>
        <p className="text-lg text-gray-600 max-w-2xl mx-auto">
          A growing collection of polished UI components ready for your next project.
        </p>
      </div>

      <div className="grid lg:grid-cols-2 gap-8">
        {/* Buttons */}
        <Card variant="bordered" padding="lg">
          <CardHeader>
            <CardTitle>Buttons</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap gap-3">
              <Button variant="primary">Primary</Button>
              <Button variant="secondary">Secondary</Button>
              <Button variant="outline">Outline</Button>
              <Button variant="ghost">Ghost</Button>
              <Button variant="danger">Danger</Button>
              <Button variant="success">Success</Button>
            </div>
            <div className="flex flex-wrap gap-3 mt-4">
              <Button size="sm">Small</Button>
              <Button size="md">Medium</Button>
              <Button size="lg">Large</Button>
              <Button isLoading>Loading</Button>
            </div>
            <div className="flex flex-wrap gap-3 mt-4">
              <Button leftIcon={<PlusIcon size={16} />}>With Icon</Button>
              <Button rightIcon={<CheckIcon size={16} />} variant="success">
                Confirmed
              </Button>
            </div>
          </CardContent>
        </Card>

        {/* Inputs */}
        <Card variant="bordered" padding="lg">
          <CardHeader>
            <CardTitle>Inputs</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <Input label="Email" placeholder="Enter your email" />
            <Input
              label="Search"
              placeholder="Search..."
              leftIcon={<SearchIcon size={18} />}
            />
            <Input
              label="With Error"
              placeholder="Something went wrong"
              error="This field is required"
            />
            <Textarea 
              label="Message" 
              placeholder="Type your message here..."
              hint="Max 500 characters"
            />
          </CardContent>
        </Card>

        {/* Badges */}
        <Card variant="bordered" padding="lg">
          <CardHeader>
            <CardTitle>Badges</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap gap-2">
              <Badge variant="primary">Primary</Badge>
              <Badge variant="secondary">Secondary</Badge>
              <Badge variant="outline">Outline</Badge>
              <Badge variant="success">Success</Badge>
              <Badge variant="danger">Danger</Badge>
            </div>
            <div className="flex flex-wrap gap-2 mt-4">
              <Badge variant="primary" dot>Active</Badge>
              <Badge variant="success" dot>Online</Badge>
              <Badge variant="danger" dot>Offline</Badge>
            </div>
            <div className="flex flex-wrap gap-2 mt-4">
              <Badge size="sm">Small</Badge>
              <Badge size="md">Medium</Badge>
              <Badge size="lg">Large</Badge>
            </div>
          </CardContent>
        </Card>

        {/* Avatars & Spinners */}
        <Card variant="bordered" padding="lg">
          <CardHeader>
            <CardTitle>Avatars & Loading</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex items-center gap-3 mb-6">
              <Avatar name="John Doe" size="xs" />
              <Avatar name="Jane Smith" size="sm" />
              <Avatar name="Bob Wilson" size="md" />
              <Avatar name="Alice Brown" size="lg" />
              <Avatar name="Charlie Davis" size="xl" />
            </div>
            <div className="flex items-center gap-3 mb-6">
              <Avatar name="Online User" status="online" />
              <Avatar name="Away User" status="away" />
              <Avatar name="Busy User" status="busy" />
              <Avatar name="Offline User" status="offline" />
            </div>
            <div className="flex items-center gap-4">
              <Spinner size="xs" />
              <Spinner size="sm" />
              <Spinner size="md" />
              <Spinner size="lg" />
              <Spinner size="xl" />
            </div>
          </CardContent>
        </Card>
      </div>
    </Section>
  );
};
