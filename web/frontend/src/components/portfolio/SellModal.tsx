// ABOUTME: 卖出操作弹窗组件，包含股票选择、卖出日期、价格、股数和实时盈亏预览。
// Feature #123: 前端手动操作（卖出）

import { useState, useMemo } from 'react'
import { Modal, Form, InputNumber, DatePicker, Select, Typography } from 'antd'
import dayjs from 'dayjs'
import type { SellRequest, HoldingRecord } from '../../types/portfolio'

interface SellModalProps {
  visible: boolean
  holdings: HoldingRecord[]
  onClose: () => void
  onConfirm: (data: SellRequest) => void
  loading?: boolean
  defaultCode?: string
}

function SellModal({ visible, holdings, onClose, onConfirm, loading, defaultCode }: SellModalProps) {
  const [form] = Form.useForm()
  const [selectedCode, setSelectedCode] = useState<string>(defaultCode || '')

  const selectedHolding = useMemo(
    () => holdings.find(h => h.code === selectedCode),
    [holdings, selectedCode],
  )

  // 实时盈亏预览
  const sellPrice = Form.useWatch('sell_price', form)
  const sellShares = Form.useWatch('sell_shares', form)

  const pnlPreview = useMemo(() => {
    if (!selectedHolding || !sellPrice || !sellShares) return null
    const pnl = (sellPrice - selectedHolding.buy_price) * sellShares
    return pnl
  }, [selectedHolding, sellPrice, sellShares])

  const handleOk = async () => {
    try {
      const values = await form.validateFields()
      onConfirm({
        code: values.code,
        sell_date: values.sell_date.format('YYYY-MM-DD'),
        sell_price: values.sell_price,
        shares: values.sell_shares,
        exit_reason: values.exit_reason || '',
      })
      form.resetFields()
      setSelectedCode('')
    } catch {
      // validation failed
    }
  }

  return (
    <Modal
      title="卖出"
      open={visible}
      onOk={handleOk}
      onCancel={() => { form.resetFields(); setSelectedCode(''); onClose() }}
      confirmLoading={loading}
      okText="确认"
      cancelText="取消"
      data-testid="sell-modal"
      okButtonProps={{ 'data-testid': 'sell-confirm-btn' } as any}
      destroyOnClose
    >
      <Form
        form={form}
        layout="vertical"
        initialValues={{
          sell_date: dayjs(),
          code: defaultCode || undefined,
        }}
      >
        <Form.Item
          name="code"
          label="股票代码"
          rules={[{ required: true, message: '请选择股票' }]}
        >
          <Select
            data-testid="sell-form-code"
            placeholder="请选择要卖出的股票"
            onChange={(v) => setSelectedCode(v)}
            options={holdings.map(h => ({
              label: `${h.code} ${h.name} (持有 ${h.shares} 股)`,
              value: h.code,
            }))}
          />
        </Form.Item>
        <Form.Item
          name="sell_date"
          label="卖出日期"
          rules={[{ required: true, message: '请选择卖出日期' }]}
        >
          <DatePicker style={{ width: '100%' }} />
        </Form.Item>
        <Form.Item
          name="sell_price"
          label="卖出价格"
          rules={[{ required: true, message: '请输入卖出价格' }]}
        >
          <InputNumber
            data-testid="sell-form-price"
            min={0.01}
            step={0.01}
            style={{ width: '100%' }}
            placeholder="请输入卖出价格"
          />
        </Form.Item>
        <Form.Item
          name="sell_shares"
          label="卖出股数"
          rules={[
            { required: true, message: '请输入卖出股数' },
            {
              validator: (_, value) => {
                if (selectedHolding && value > selectedHolding.shares) {
                  return Promise.reject(`不能超过持仓股数 ${selectedHolding.shares}`)
                }
                return Promise.resolve()
              },
            },
          ]}
        >
          <InputNumber
            data-testid="sell-form-shares"
            min={1}
            step={100}
            max={selectedHolding?.shares}
            style={{ width: '100%' }}
            placeholder={selectedHolding ? `最多 ${selectedHolding.shares} 股` : '请先选择股票'}
          />
        </Form.Item>
        <Form.Item name="exit_reason" label="退出原因">
          <Select
            placeholder="请选择退出原因"
            allowClear
            options={[
              { label: '止盈', value: '止盈' },
              { label: '止损', value: '止损' },
              { label: '策略信号', value: '策略信号' },
              { label: '其他', value: '其他' },
            ]}
          />
        </Form.Item>
      </Form>

      {pnlPreview !== null && (
        <div data-testid="sell-pnl-preview" style={{ marginTop: 8, textAlign: 'center' }}>
          <Typography.Text>预估盈亏：</Typography.Text>
          <Typography.Text
            strong
            style={{ color: pnlPreview > 0 ? '#52c41a' : pnlPreview < 0 ? '#ff4d4f' : '#999' }}
          >
            {pnlPreview > 0 ? '+' : ''}¥{pnlPreview.toFixed(2)}
          </Typography.Text>
        </div>
      )}
    </Modal>
  )
}

export default SellModal
