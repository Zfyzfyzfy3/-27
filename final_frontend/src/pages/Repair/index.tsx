import { ToolOutlined } from '@ant-design/icons';

import ChatPanel from '../../components/ChatPanel';

export default function RepairPage() {
  return (
    <ChatPanel
      module="repair"
      title="售后2 · 售后维修"
      subtitle="常见故障排查与上门报修指引"
      icon={<ToolOutlined />}
    />
  );
}
