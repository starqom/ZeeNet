import { Bar, BarChart, ResponsiveContainer, XAxis, YAxis } from 'recharts'

const digits = new Intl.NumberFormat('fa-IR')

export function Overview({
  data,
}: {
  data: { name: string; total: number }[]
}) {
  return (
    <div dir='ltr' aria-hidden='true'>
      <ResponsiveContainer width='100%' height={350}>
        <BarChart data={data}>
          <XAxis
            dataKey='name'
            stroke='#888888'
            fontSize={12}
            tickLine={false}
            axisLine={false}
          />
          <YAxis
            stroke='#888888'
            fontSize={12}
            tickLine={false}
            axisLine={false}
            allowDecimals={false}
            tickFormatter={(value: number) => digits.format(value)}
          />
          <Bar
            dataKey='total'
            fill='currentColor'
            radius={[4, 4, 0, 0]}
            className='fill-primary'
            isAnimationActive={false}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
