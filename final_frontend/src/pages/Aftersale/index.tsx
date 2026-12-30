import { CustomerServiceOutlined } from '@ant-design/icons';

import ChatPanel from '../../components/ChatPanel';

export default function AftersalePage() {
  return (
    <ChatPanel
      module="aftersale"
      title="售后1 · 售后服务"
      subtitle="退换货、保修政策、发票与物流咨询"
      icon={<CustomerServiceOutlined />}
    />
  );
}
