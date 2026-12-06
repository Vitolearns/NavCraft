#include <algorithm>
#include <chrono>
#include <memory>
#include <string>

#include "geometry_msgs/msg/twist.hpp"
#include "rclcpp/rclcpp.hpp"
#include "navcraft_interfaces/msg/safety_state.hpp"
#include "navcraft_interfaces/srv/set_control_mode.hpp"
#include "navcraft_control/cmd_vel_safety.hpp"
#include "std_msgs/msg/bool.hpp"
#include "std_msgs/msg/string.hpp"
#include "std_srvs/srv/set_bool.hpp"

using namespace std::chrono_literals;
using SteadyClock = std::chrono::steady_clock;

// Unified fail-closed velocity gate shared by navigation, SLAM, and tracking modes.
// Uses std::chrono::steady_clock for freshness watchdogs and exposes a single
// /emergency_stop (SetBool) service across all modes.
class CmdVelSafetyGateNode final : public rclcpp::Node {
 public:
  CmdVelSafetyGateNode() : Node("cmd_vel_safety_gate_node") {
    input_topic_ = declare_parameter<std::string>("input_topic", "/nav2_cmd_vel");
    output_topic_ = declare_parameter<std::string>("output_topic", "/cmd_vel");
    execution_state_topic_ =
        declare_parameter<std::string>("execution_state_topic", "/execution_state");
    require_mission_running_ = declare_parameter<bool>("require_mission_running", true);
    active_source_hint_ = declare_parameter<std::string>("default_source", "nav2");
    watchdog_timeout_ms_ =
        std::max(1, static_cast<int>(declare_parameter<int>("watchdog_timeout_ms", 300)));
    state_timeout_ms_ =
        std::max(1, static_cast<int>(declare_parameter<int>("state_timeout_ms", 300)));
    publish_period_ms_ =
        std::max(5, static_cast<int>(declare_parameter<int>("publish_period_ms", 20)));
    max_linear_x_mps_ = declare_parameter<double>("max_linear_x_mps", 0.5);
    max_angular_z_radps_ = declare_parameter<double>("max_angular_z_radps", 1.2);
    dynamic_angular_limit_radps_ =
        declare_parameter<double>("dynamic_angular_limit_radps", 0.6);
    zero_unused_axes_ = declare_parameter<bool>("zero_unused_axes", true);

    cmd_pub_ = create_publisher<geometry_msgs::msg::Twist>(output_topic_, 10);
    active_pub_ = create_publisher<std_msgs::msg::String>("/cmd_vel_mux/active_source", 10);
    estop_state_pub_ = create_publisher<std_msgs::msg::Bool>("/emergency_stop/state", 10);
    takeover_state_pub_ = create_publisher<std_msgs::msg::Bool>("/cmd_vel_mux/manual_takeover", 10);
    takeover_lock_pub_ =
        create_publisher<std_msgs::msg::Bool>("/cmd_vel_mux/manual_takeover_lock", 10);

    cmd_sub_ = create_subscription<geometry_msgs::msg::Twist>(
        input_topic_, 10, [this](geometry_msgs::msg::Twist::SharedPtr msg) {
          last_twist_ = *msg;
          command_at_ = SteadyClock::now();
          received_ = true;
        });
    if (require_mission_running_) {
      state_sub_ = create_subscription<std_msgs::msg::String>(
          execution_state_topic_, 10, [this](std_msgs::msg::String::SharedPtr msg) {
            mission_running_ = (msg->data == "RUNNING");
            state_at_ = SteadyClock::now();
            state_received_ = true;
            if (!mission_running_) {
              ClearCachedCommand();
              Tick();
            }
          });
    }
    takeover_sub_ = create_subscription<std_msgs::msg::Bool>(
        "/manual_takeover/state", 10,
        [this](std_msgs::msg::Bool::SharedPtr msg) { manual_takeover_ = msg->data; });
    safety_sub_ = create_subscription<navcraft_interfaces::msg::SafetyState>(
        "/safety_state", 10, [this](navcraft_interfaces::msg::SafetyState::SharedPtr msg) {
          runtime_safety_stop_ = msg->safety_stop;
          dynamic_speed_limit_mps_ = msg->effective_speed_limit_mps;
        });

    v2_set_source_srv_ = create_service<navcraft_interfaces::srv::SetControlMode>(
        "/set_cmd_source",
        [this](const std::shared_ptr<navcraft_interfaces::srv::SetControlMode::Request> request,
               std::shared_ptr<navcraft_interfaces::srv::SetControlMode::Response> response) {
          SetSourceHint(request, response);
        });
    estop_srv_ = create_service<std_srvs::srv::SetBool>(
        "/emergency_stop",
        [this](const std::shared_ptr<std_srvs::srv::SetBool::Request> request,
               std::shared_ptr<std_srvs::srv::SetBool::Response> response) {
          emergency_stop_ = request->data;
          ClearCachedCommand();
          Tick();
          response->success = true;
          response->message =
              emergency_stop_ ? "latched" : "released; awaiting fresh velocity";
        });

    timer_ = create_wall_timer(
        std::chrono::milliseconds(publish_period_ms_), [this]() { Tick(); });
  }

 private:
  void ClearCachedCommand() {
    last_twist_ = navcraft_control::MakeZeroTwist();
    command_at_ = {};
    received_ = false;
  }

  template <typename RequestT, typename ResponseT>
  void SetSourceHint(const std::shared_ptr<RequestT>& request, const std::shared_ptr<ResponseT>& response) {
    if (request->mode != "nav2" && request->mode != "tracking" && request->mode != "teleop" &&
        request->mode != "twist_mux") {
      response->success = false;
      response->message = "unknown cmd source: " + request->mode;
      return;
    }
    active_source_hint_ = request->mode;
    response->success = true;
    response->message =
        "cmd source hint set to " + active_source_hint_ + "; twist_mux still arbitrates by priority";
  }

  bool IsFresh(const bool received, const SteadyClock::time_point& stamp, const int timeout_ms,
               const SteadyClock::time_point& now_point) const {
    if (!received) {
      return false;
    }
    return (now_point - stamp) < std::chrono::milliseconds(timeout_ms);
  }

  void PublishState() {
    std_msgs::msg::String active_msg;
    const std::string state_hint =
        active_source_hint_ == "twist_mux" ? "twist_mux" : "twist_mux:" + active_source_hint_;
    active_msg.data = navcraft_control::DescribeCommandState(
        emergency_stop_, runtime_safety_stop_, manual_takeover_, state_hint);
    active_pub_->publish(active_msg);

    std_msgs::msg::Bool estop_msg;
    estop_msg.data = emergency_stop_;
    estop_state_pub_->publish(estop_msg);

    std_msgs::msg::Bool takeover_msg;
    takeover_msg.data = manual_takeover_;
    takeover_state_pub_->publish(takeover_msg);
    takeover_lock_pub_->publish(takeover_msg);
  }

  void Tick() {
    PublishState();

    const auto now_point = SteadyClock::now();
    navcraft_control::CmdVelSafetyGateRequest gate_request;
    gate_request.input_twist = received_ ? last_twist_ : navcraft_control::MakeZeroTwist();
    gate_request.emergency_stop = emergency_stop_;
    gate_request.runtime_safety_stop = runtime_safety_stop_;
    gate_request.require_mission_running = require_mission_running_;
    gate_request.mission_running = mission_running_;
    gate_request.mission_state_fresh =
        IsFresh(state_received_, state_at_, state_timeout_ms_, now_point);
    gate_request.input_available = received_;
    gate_request.input_fresh =
        IsFresh(received_, command_at_, watchdog_timeout_ms_, now_point);
    gate_request.max_linear_x_mps = max_linear_x_mps_;
    gate_request.max_angular_z_radps = max_angular_z_radps_;
    gate_request.dynamic_speed_limit_mps = dynamic_speed_limit_mps_;
    gate_request.dynamic_angular_limit_radps = dynamic_angular_limit_radps_;
    gate_request.zero_unused_axes = zero_unused_axes_;
    const auto gate_decision = navcraft_control::EvaluateCmdVelSafetyGate(gate_request);

    if (gate_decision.stop_reason == navcraft_control::CmdVelStopReason::kInputUnavailable) {
      RCLCPP_DEBUG_THROTTLE(get_logger(), *get_clock(), 2000,
                            "no cmd_vel received on '%s'; publishing zero twist",
                            input_topic_.c_str());
    } else if (gate_decision.stop_reason == navcraft_control::CmdVelStopReason::kInputStale) {
      RCLCPP_DEBUG_THROTTLE(get_logger(), *get_clock(), 2000,
                            "cmd_vel on '%s' watchdog expired; publishing zero twist",
                            input_topic_.c_str());
    }
    cmd_pub_->publish(gate_decision.output_twist);
  }

  std::string input_topic_;
  std::string output_topic_;
  std::string execution_state_topic_;
  std::string active_source_hint_;
  bool require_mission_running_ = true;
  int watchdog_timeout_ms_ = 300;
  int state_timeout_ms_ = 300;
  int publish_period_ms_ = 20;
  double max_linear_x_mps_ = 0.5;
  double max_angular_z_radps_ = 1.2;
  bool zero_unused_axes_ = true;
  bool emergency_stop_ = false;
  bool manual_takeover_ = false;
  bool runtime_safety_stop_ = false;
  bool mission_running_ = false;
  bool state_received_ = false;
  bool received_ = false;
  double dynamic_speed_limit_mps_ = 0.0;
  double dynamic_angular_limit_radps_ = 0.6;
  SteadyClock::time_point state_at_{};
  SteadyClock::time_point command_at_{};
  geometry_msgs::msg::Twist last_twist_;
  rclcpp::Subscription<geometry_msgs::msg::Twist>::SharedPtr cmd_sub_;
  rclcpp::Subscription<std_msgs::msg::String>::SharedPtr state_sub_;
  rclcpp::Subscription<std_msgs::msg::Bool>::SharedPtr takeover_sub_;
  rclcpp::Subscription<navcraft_interfaces::msg::SafetyState>::SharedPtr safety_sub_;
  rclcpp::Publisher<geometry_msgs::msg::Twist>::SharedPtr cmd_pub_;
  rclcpp::Publisher<std_msgs::msg::String>::SharedPtr active_pub_;
  rclcpp::Publisher<std_msgs::msg::Bool>::SharedPtr estop_state_pub_;
  rclcpp::Publisher<std_msgs::msg::Bool>::SharedPtr takeover_state_pub_;
  rclcpp::Publisher<std_msgs::msg::Bool>::SharedPtr takeover_lock_pub_;
  rclcpp::Service<navcraft_interfaces::srv::SetControlMode>::SharedPtr v2_set_source_srv_;
  rclcpp::Service<std_srvs::srv::SetBool>::SharedPtr estop_srv_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char** argv) {
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<CmdVelSafetyGateNode>());
  rclcpp::shutdown();
  return 0;
}
