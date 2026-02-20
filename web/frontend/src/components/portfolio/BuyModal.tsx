// ABOUTME: 买入操作弹窗组件，包含股票代码、名称、买入日期、价格、股数等表单字段。
// Feature #123: 前端手动操作（买入）

import { Modal, Form, Input, InputNumber, DatePicker } from 'antd'
import dayjs from 'dayjs'
import type { BuyRequest } from '../../types/portfolio'

interface BuyModalProps {
  visible: boolean
  onClose: () => void
  onConfirm: (data: BuyRequest) => void
  loading?: boolean
}

function BuyModal({ visible, onClose, onConfirm, loading }: BuyModalProps) {
  const [form] = Form.useForm()

  const handleOk = async () => {
    try {
      const values = await form.validateFields()
      onConfirm({
        code: values.code,
        name: values.name || '',
        buy_date: values.buy_date.format('YYYY-MM-DD'),
        buy_price: values.buy_price,
        shares: values.shares,
        strategy_name: values.strategy_name || '',
        industry: values.industry || '',
      })
      form.resetFields()
    } catch {
      // validation failed
    }
  }

  return (
    <Modal
      title="买入"
      open={visible}
      onOk={handleOk}
      onCancel={() => { form.resetFields(); onClose() }}
      confirmLoading={loading}
      okText="确认"
      cancelText="取消"
      data-testid="buy-modal"
      okButtonProps={{ 'data-testid': 'buy-confirm-btn' } as any}
      destroyOnClose
    >
      <Form form={form} layout="vertical" initialValues={{ buy_date: dayjs() }}>
        <Form.Item
          name="code"
          label="股票代码"
          rules={[{ required: true, message: '请输入股票代码' }]}
        >
          <Input data-testid="buy-form-code" placeholder="如 000001" />
        </Form.Item>
        <Form.Item name="name" label="股票名称">
          <Input placeholder="如 平安银行" />
        </Form.Item>
        <Form.Item
          name="buy_date"
          label="买入日期"
          rules={[{ required: true, message: '请选择买入日期' }]}
        >
          <DatePicker style={{ width: '100%' }} />
        </Form.Item>
        <Form.Item
          name="buy_price"
          label="买入价格"
          rules={[{ required: true, message: '请输入买入价格' }]}
        >
          <InputNumber
            data-testid="buy-form-price"
            min={0.01}
            step={0.01}
            style={{ width: '100%' }}
            placeholder="请输入买入价格"
          />
        </Form.Item>
        <Form.Item
          name="shares"
          label="买入股数"
          rules={[{ required: true, message: '请输入买入股数' }]}
        >
          <InputNumber
            data-testid="buy-form-shares"
            min={1}
            step={100}
            style={{ width: '100%' }}
            placeholder="请输入买入股数"
          />
        </Form.Item>
        <Form.Item name="strategy_name" label="策略名称">
          <Input placeholder="如 bbi_kdj" />
        </Form.Item>
        <Form.Item name="industry" label="行业">
          <Input placeholder="如 银行" />
        </Form.Item>
      </Form>
    </Modal>
  )
}

export default BuyModal
