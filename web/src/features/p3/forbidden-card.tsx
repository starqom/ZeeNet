import { ShieldAlert } from 'lucide-react'
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'

export function ForbiddenCard({
  title = 'دسترسی مجاز نیست',
  description,
}: {
  title?: string
  description: string
}) {
  return (
    <Card role='alert' data-testid='forbidden-card' className='max-w-xl'>
      <CardHeader>
        <CardTitle className='flex items-center gap-2'>
          <ShieldAlert aria-hidden='true' className='size-5' />
          {title}
        </CardTitle>
        <CardDescription className='leading-6'>{description}</CardDescription>
      </CardHeader>
    </Card>
  )
}
