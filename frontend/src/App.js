"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
const react_1 = __importDefault(require("react"));
const react_query_1 = require("@tanstack/react-query");
const react_router_dom_1 = require("react-router-dom");
const DashboardPage_1 = require("./pages/DashboardPage");
const TaskPlannerPage_1 = require("./pages/TaskPlannerPage");
const AgentMonitorPage_1 = require("./pages/AgentMonitorPage");
const ExecutionTimelinePage_1 = require("./pages/ExecutionTimelinePage");
const ApprovalCenterPage_1 = require("./pages/ApprovalCenterPage");
const ProjectWorkspacePage_1 = require("./pages/ProjectWorkspacePage");
const MemoryRAGPage_1 = require("./pages/MemoryRAGPage");
const DebuggingCenterPage_1 = require("./pages/DebuggingCenterPage");
const SettingsPage_1 = require("./pages/SettingsPage");
const queryClient = new react_query_1.QueryClient();
function App() {
    return (<react_query_1.QueryClientProvider client={queryClient}>
      <SessionProvider>
        <Router>
          <navMain>
            <react_router_dom_1.Routes>
              <react_router_dom_1.Route path="/" element={<DashboardPage_1.DashboardPage />}/>
              <react_router_dom_1.Route path="/workspace" element={<ProjectWorkspacePage_1.ProjectWorkspacePage />}/>
              <react_router_dom_1.Route path="/tasks" element={<TaskPlannerPage_1.TaskPlannerPage />}/>
              <react_router_dom_1.Route path="/agents" element={<AgentMonitorPage_1.AgentMonitorPage />}/>
              <react_router_dom_1.Route path="/timeline" element={<ExecutionTimelinePage_1.ExecutionTimelinePage />}/>
              <react_router_dom_1.Route path="/approvals" element={<ApprovalCenterPage_1.ApprovalCenterPage />}/>
              <react_router_dom_1.Route path="/memory" element={<MemoryRAGPage_1.MemoryRAGPage />}/>
              <react_router_dom_1.Route path="/debugging" element={<DebuggingCenterPage_1.DebuggingCenterPage />}/>
              <react_router_dom_1.Route path="/settings" element={<SettingsPage_1.SettingsPage />}/>
            </react_router_dom_1.Routes>
          </navMain>
        </Router>
      </SessionProvider>
    </react_query_1.QueryClientProvider>);
}
exports.default = App;
