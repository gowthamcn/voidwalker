"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.router = void 0;
var _reactRouterDom = require("react-router-dom");
var _App = _interopRequireDefault(require("./App"));
var _DashboardPage = _interopRequireDefault(require("./pages/DashboardPage"));
var _TaskPlannerPage = _interopRequireDefault(require("./pages/TaskPlannerPage"));
var _AgentMonitorPage = _interopRequireDefault(require("./pages/AgentMonitorPage"));
var _ExecutionTimelinePage = _interopRequireDefault(require("./pages/ExecutionTimelinePage"));
var _ApprovalCenterPage = _interopRequireDefault(require("./pages/ApprovalCenterPage"));
var _ProjectWorkspacePage = _interopRequireDefault(require("./pages/ProjectWorkspacePage"));
var _MemoryRAGPage = _interopRequireDefault(require("./pages/MemoryRAGPage"));
var _DebuggingCenterPage = _interopRequireDefault(require("./pages/DebuggingCenterPage"));
var _SettingsPage = _interopRequireDefault(require("./pages/SettingsPage"));
function _interopRequireDefault(obj) { return obj && obj.__esModule ? obj : { default: obj }; }
exports.router = (0, _reactRouterDom.createBrowserRouter)([
    {
        path: '/',
        Component: _App.default,
        children: [
            { index: true, element: <_DashboardPage.default /> },
            { path: 'workspace', element: <_ProjectWorkspacePage.default /> },
            { path: 'tasks', element: <_TaskPlannerPage.default /> },
            { path: 'agents', element: <_AgentMonitorPage.default /> },
            { path: 'timeline', element: <_ExecutionTimelinePage.default /> },
            { path: 'approvals', element: <_ApprovalCenterPage.default /> },
            { path: 'memory', element: <_MemoryRAGPage.default /> },
            { path: 'debugging', element: <_DebuggingCenterPage.default /> },
            { path: 'settings', element: <_SettingsPage.default /> },
        ],
    },
]);
