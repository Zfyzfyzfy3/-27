import { NavLink, Outlet } from 'react-router-dom';
import {
  BulbOutlined,
  CustomerServiceOutlined,
  ToolOutlined,
  RobotOutlined,
} from '@ant-design/icons';

const NAV_ITEMS = [
  {
    to: '/presale',
    label: '售前',
    desc: '选购与参数咨询',
    icon: <BulbOutlined />,
  },
  {
    to: '/aftersale',
    label: '售后1',
    desc: '退换货与保修服务',
    icon: <CustomerServiceOutlined />,
  },
  {
    to: '/repair',
    label: '售后2',
    desc: '故障排查与报修',
    icon: <ToolOutlined />,
  },
];

export default function MainLayout() {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-logo">
            <RobotOutlined />
          </div>
          <div>
            <div className="brand-title">小米电视客服</div>
            <div className="brand-sub">Xiaomi TV Assistant</div>
          </div>
        </div>

        <nav className="nav">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => `nav-item${isActive ? ' active' : ''}`}
              title={item.label}
            >
              {item.icon}
              <span className="nav-text">
                {item.label}
                <span className="nav-desc">{item.desc}</span>
              </span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          毕业设计演示界面
          <br />
          回复由前端本地模拟
        </div>
      </aside>

      <main className="main">
        <Outlet />
      </main>
    </div>
  );
}
