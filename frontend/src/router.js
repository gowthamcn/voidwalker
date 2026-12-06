"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.router = void 0;
const react_router_dom_1 = require("react-router-dom");
const App_1 = __importDefault(require("./App"));
const DashboardPage_1 = __importDefault(require("./pages/DashboardPage"));
const TaskPlannerPage_1 = __importDefault(require("./pages/TaskPlannerPage"));
const AgentMonitorPage_1 = __importDefault(require("./pages/AgentMonitorPage"));
const ExecutionTimelinePage_1 = __importDefault(require("./pages/ExecutionTimelinePage"));
const ApprovalCenterPage_1 = __importDefault(require("./pages/ApprovalCenterPage"));
const ProjectWorkspacePage_1 = __importDefault(require("./pages/ProjectWorkspacePage"));
const MemoryRAGPage_1 = __importDefault(require("./pages/MemoryRAGPage"));
const DebuggingCenterPage_1 = __importDefault(require("./pages/DebuggingCenterPage"));
const SettingsPage_1 = __importDefault(require("./pages/SettingsPage"));
exports.router = (0, react_router_dom_1.createBrowserRouter)([
    {
        path: '/',
        Component: App_1.default,
        children: [
            { index: true, element: <DashboardPage_1.default /> },
            { path: 'workspace', element: <ProjectWorkspacePage_1.default /> },
            { path: 'tasks', element: <TaskPlannerPage_1.default /> },
            { path: 'agents', element: <AgentMonitorPage_1.default /> },
            { path: 'timeline', element: <ExecutionTimelinePage_1.default /> },
            { path: 'approvals', element: <ApprovalCenterPage_1.default /> },
            { path: 'memory', element: <MemoryRAGPage_1.default /> },
            { path: 'debugging', element: <DebuggingCenterPage_1.default /> },
            { path: 'settings', element: <SettingsPage_1.default /> },
        ],
    },
]);
exports.default = exports.router;
