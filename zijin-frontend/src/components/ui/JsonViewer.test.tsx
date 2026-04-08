/**
 * JsonViewer 组件测试
 */
import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { JsonViewer } from './JsonViewer'

describe('JsonViewer', () => {
  describe('基本渲染', () => {
    it('渲染简单值', () => {
      render(<JsonViewer data="test" />)
      
      expect(screen.getByText('"test"')).toBeInTheDocument()
    })

    it('渲染 null', () => {
      render(<JsonViewer data={null} />)
      
      expect(screen.getByText('null')).toBeInTheDocument()
    })

    it('渲染布尔值', () => {
      render(<JsonViewer data={true} />)
      
      expect(screen.getByText('true')).toBeInTheDocument()
    })

    it('渲染数字', () => {
      render(<JsonViewer data={42} />)
      
      expect(screen.getByText('42')).toBeInTheDocument()
    })
  })

  describe('对象渲染', () => {
    it('渲染简单对象', async () => {
      const user = userEvent.setup()
      render(<JsonViewer data={{ name: 'test', value: 123 }} />)
      
      // 对象默认是折叠的，需要先点击展开
      const toggleButton = screen.getByText(/{...}/)
      await user.click(toggleButton)
      
      // 展开后应该能看到键值对
      expect(screen.getByText('name:')).toBeInTheDocument()
      expect(screen.getByText('value:')).toBeInTheDocument()
    })

    it('点击展开/折叠对象', async () => {
      const user = userEvent.setup()
      render(<JsonViewer data={{ nested: { value: 'test' } }} />)
      
      const toggleButton = screen.getByText(/{...}/)
      await user.click(toggleButton)
      
      expect(screen.getByText('nested:')).toBeInTheDocument()
    })
  })

  describe('数组渲染', () => {
    it('渲染数组', () => {
      render(<JsonViewer data={[1, 2, 3]} />)
      
      expect(screen.getByText(/\[3\]/)).toBeInTheDocument()
    })

    it('点击展开/折叠数组', async () => {
      const user = userEvent.setup()
      render(<JsonViewer data={['a', 'b', 'c']} />)
      
      const toggleButton = screen.getByText(/\[3\]/)
      await user.click(toggleButton)
      
      expect(screen.getByText('"a"')).toBeInTheDocument()
    })
  })

  describe('嵌套结构', () => {
    it('渲染嵌套对象', async () => {
      const user = userEvent.setup()
      const data = {
        user: {
          name: 'John',
          age: 30,
        },
      }
      
      render(<JsonViewer data={data} />)
      
      const toggleButton = screen.getByText(/{...}/)
      await user.click(toggleButton)
      
      expect(screen.getByText('user:')).toBeInTheDocument()
    })
  })
})

