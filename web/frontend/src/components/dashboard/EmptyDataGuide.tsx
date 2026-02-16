import { Button, Result } from 'antd'
import { DatabaseOutlined } from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'

function EmptyDataGuide() {
  const navigate = useNavigate()

  return (
    <div data-testid="empty-data-guide">
      <Result
        icon={<DatabaseOutlined style={{ color: '#bfbfbf' }} />}
        title="数据目录未初始化"
        subTitle="请先同步市场数据，开始你的量化交易之旅"
        extra={
          <Button type="primary" onClick={() => navigate('/data-management')}>
            同步数据
          </Button>
        }
      />
    </div>
  )
}

export default EmptyDataGuide
