import {
  DataTable,
  type DataTableColumn,
} from '@/components/panel/data-table'
import type { RecipientSnapshotItem } from '@/stores/p3-api'
import { contactDisplayName, recipientSourceLabel } from '@/shared/p3'

const recipientColumns: readonly DataTableColumn<RecipientSnapshotItem>[] = [
  {
    id: 'mobile',
    header: 'شماره موبایل',
    cell: (item) => (
      <bdi dir='ltr' className='font-mono text-xs'>
        {item.mobile}
      </bdi>
    ),
  },
  {
    id: 'name',
    header: 'نام',
    cell: (item) => contactDisplayName(item) || '—',
  },
  {
    id: 'source',
    header: 'منبع',
    cell: (item) => recipientSourceLabel(item.source),
  },
]

export function RecipientItemsTable({
  items,
  testId = 'recipient-items-table',
  caption = 'فهرست گیرندگان یکتا',
}: {
  items: readonly RecipientSnapshotItem[]
  testId?: string
  caption?: string
}) {
  return (
    <DataTable
      testId={testId}
      columns={recipientColumns}
      rows={items}
      rowKey={(item) => item.mobile}
      caption={caption}
      state={items.length === 0 ? 'empty' : 'ready'}
      emptyTitle='گیرنده‌ای در این فهرست نیست'
      emptyMessage='این فهرست هیچ گیرندهٔ یکتایی ندارد.'
      minTableWidthClass='min-w-[460px]'
    />
  )
}
