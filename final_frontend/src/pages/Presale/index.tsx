import { BulbOutlined } from '@ant-design/icons';

import ChatPanel from '../../components/ChatPanel';

export default function PresalePage() {
  return (
    <ChatPanel
      module="presale"
      title="售前咨询"
      subtitle="小米电视选购、参数对比与预算推荐"
      icon={<BulbOutlined />}
    />
  );
}
