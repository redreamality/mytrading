import { Alert, Button } from 'antd'
import { useNavigate } from 'react-router-dom'

interface DataOutdatedAlertProps {
  outdated: boolean
  days: number
}

function DataOutdatedAlert({ outdated, days }: DataOutdatedAlertProps) {
  const navigate = useNavigate()

  if (!outdated) return null

  return (
    <Alert
      type="warning"
      showIcon
      banner
      message={`数据已 ${days} 天未更新，建议同步最新数据`}
      action={
        <Button size="small" type="primary" onClick={() => navigate('/data-management')}>
          立即同步
        </Button>
      }
      style={{
        marginBottom: 24,
        backgroundColor: '#fff7e6',  // Ant Design orange-1 橙色浅底
        borderColor: '#ffa940',       // Ant Design orange-5 橙色边框
      }}
      data-testid="data-outdated-alert"
    />
  )
}

export default DataOutdatedAlert
