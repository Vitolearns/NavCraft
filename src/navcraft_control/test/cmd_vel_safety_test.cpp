#include "navcraft_control/cmd_vel_safety.hpp"

#include <limits>

#include <gtest/gtest.h>

namespace {

TEST(CmdVelSafetyTest, ScalesAngularVelocityWhenLinearSpeedIsScaled) {
  geometry_msgs::msg::Twist twist;
  twist.linear.x = 1.0;
  twist.angular.z = 0.8;

  const auto limited = navcraft_control::ApplyDynamicSpeedLimit(twist, 0.25, 1.0);

  EXPECT_NEAR(limited.linear.x, 0.25, 1e-9);
  EXPECT_NEAR(limited.angular.z, 0.2, 1e-9);
}

TEST(CmdVelSafetyTest, ClampsPureRotationInDynamicSpeedLimitedZone) {
  geometry_msgs::msg::Twist twist;
  twist.angular.z = 1.4;

  const auto limited = navcraft_control::ApplyDynamicSpeedLimit(twist, 0.25, 0.5);

  EXPECT_NEAR(limited.linear.x, 0.0, 1e-9);
  EXPECT_NEAR(limited.angular.z, 0.5, 1e-9);
}

TEST(CmdVelSafetyTest, LeavesTwistUnchangedWhenLimitIsDisabled) {
  geometry_msgs::msg::Twist twist;
  twist.linear.x = 1.0;
  twist.angular.z = 1.4;

  const auto limited = navcraft_control::ApplyDynamicSpeedLimit(twist, 0.0, 0.5);

  EXPECT_NEAR(limited.linear.x, 1.0, 1e-9);
  EXPECT_NEAR(limited.angular.z, 1.4, 1e-9);
}

TEST(CmdVelSafetyTest, EvaluateCmdVelSafetyGate_EmergencyStop_PublishesZero) {
  navcraft_control::CmdVelSafetyGateRequest request;
  request.input_twist.linear.x = 0.4;
  request.input_twist.angular.z = 0.2;
  request.emergency_stop = true;

  const auto decision = navcraft_control::EvaluateCmdVelSafetyGate(request);

  EXPECT_TRUE(decision.stopped());
  EXPECT_EQ(decision.stop_reason, navcraft_control::CmdVelStopReason::kEmergencyStop);
  EXPECT_NEAR(decision.output_twist.linear.x, 0.0, 1e-9);
  EXPECT_NEAR(decision.output_twist.angular.z, 0.0, 1e-9);
}

TEST(CmdVelSafetyTest, EvaluateCmdVelSafetyGate_RuntimeSafetyStop_PublishesZero) {
  navcraft_control::CmdVelSafetyGateRequest request;
  request.input_twist.linear.x = 0.4;
  request.runtime_safety_stop = true;

  const auto decision = navcraft_control::EvaluateCmdVelSafetyGate(request);

  EXPECT_TRUE(decision.stopped());
  EXPECT_EQ(decision.stop_reason, navcraft_control::CmdVelStopReason::kRuntimeSafetyStop);
  EXPECT_NEAR(decision.output_twist.linear.x, 0.0, 1e-9);
}

TEST(CmdVelSafetyTest, EvaluateCmdVelSafetyGate_UnavailableInput_PublishesZero) {
  navcraft_control::CmdVelSafetyGateRequest request;
  request.input_twist.linear.x = 0.4;
  request.input_available = false;

  const auto decision = navcraft_control::EvaluateCmdVelSafetyGate(request);

  EXPECT_TRUE(decision.stopped());
  EXPECT_EQ(decision.stop_reason, navcraft_control::CmdVelStopReason::kInputUnavailable);
  EXPECT_NEAR(decision.output_twist.linear.x, 0.0, 1e-9);
}

TEST(CmdVelSafetyTest, EvaluateCmdVelSafetyGate_StaleInput_PublishesZero) {
  navcraft_control::CmdVelSafetyGateRequest request;
  request.input_twist.linear.x = 0.4;
  request.input_fresh = false;

  const auto decision = navcraft_control::EvaluateCmdVelSafetyGate(request);

  EXPECT_TRUE(decision.stopped());
  EXPECT_EQ(decision.stop_reason, navcraft_control::CmdVelStopReason::kInputStale);
  EXPECT_NEAR(decision.output_twist.linear.x, 0.0, 1e-9);
}

TEST(CmdVelSafetyTest, EvaluateCmdVelSafetyGate_FreshInput_AppliesDynamicLimit) {
  navcraft_control::CmdVelSafetyGateRequest request;
  request.input_twist.linear.x = 1.0;
  request.input_twist.angular.z = 0.8;
  request.dynamic_speed_limit_mps = 0.5;
  request.dynamic_angular_limit_radps = 0.6;

  const auto decision = navcraft_control::EvaluateCmdVelSafetyGate(request);

  EXPECT_FALSE(decision.stopped());
  EXPECT_EQ(decision.stop_reason, navcraft_control::CmdVelStopReason::kNone);
  EXPECT_NEAR(decision.output_twist.linear.x, 0.5, 1e-9);
  EXPECT_NEAR(decision.output_twist.angular.z, 0.4, 1e-9);
}

TEST(CmdVelSafetyTest, SelectCommandSource_ManualTakeover_ChoosesTeleop) {
  EXPECT_EQ(navcraft_control::SelectCommandSource(true, "nav2"), "teleop");
  EXPECT_EQ(navcraft_control::SelectCommandSource(false, "nav2"), "nav2");
}

TEST(CmdVelSafetyTest, DescribeCommandState_ReportsHighestPriorityState) {
  EXPECT_EQ(navcraft_control::DescribeCommandState(true, true, true, "nav2"), "emergency_stop");
  EXPECT_EQ(navcraft_control::DescribeCommandState(false, true, true, "nav2"), "safety_stop");
  EXPECT_EQ(navcraft_control::DescribeCommandState(false, false, true, "nav2"),
            "manual_takeover:teleop");
  EXPECT_EQ(navcraft_control::DescribeCommandState(false, false, false, "nav2"), "nav2");
}

TEST(CmdVelSafetyTest, EvaluateCmdVelSafetyGate_MissionNotRunning_PublishesZero) {
  navcraft_control::CmdVelSafetyGateRequest request;
  request.input_twist.linear.x = 0.3;
  request.require_mission_running = true;
  request.mission_running = false;
  request.mission_state_fresh = true;

  const auto decision = navcraft_control::EvaluateCmdVelSafetyGate(request);

  EXPECT_TRUE(decision.stopped());
  EXPECT_EQ(decision.stop_reason, navcraft_control::CmdVelStopReason::kMissionNotRunning);
  EXPECT_NEAR(decision.output_twist.linear.x, 0.0, 1e-9);
}

TEST(CmdVelSafetyTest, EvaluateCmdVelSafetyGate_MissionStateStale_PublishesZero) {
  navcraft_control::CmdVelSafetyGateRequest request;
  request.input_twist.linear.x = 0.3;
  request.require_mission_running = true;
  request.mission_running = true;
  request.mission_state_fresh = false;

  const auto decision = navcraft_control::EvaluateCmdVelSafetyGate(request);

  EXPECT_TRUE(decision.stopped());
  EXPECT_EQ(decision.stop_reason, navcraft_control::CmdVelStopReason::kMissionStateStale);
  EXPECT_NEAR(decision.output_twist.linear.x, 0.0, 1e-9);
}

TEST(CmdVelSafetyTest, EvaluateCmdVelSafetyGate_NonFiniteCommand_PublishesZero) {
  navcraft_control::CmdVelSafetyGateRequest request;
  request.input_twist.linear.x = std::numeric_limits<double>::quiet_NaN();

  const auto decision = navcraft_control::EvaluateCmdVelSafetyGate(request);

  EXPECT_TRUE(decision.stopped());
  EXPECT_EQ(decision.stop_reason, navcraft_control::CmdVelStopReason::kNonFiniteCommand);
  EXPECT_NEAR(decision.output_twist.linear.x, 0.0, 1e-9);
}

TEST(CmdVelSafetyTest, EvaluateCmdVelSafetyGate_ClampsBoundsAndZeroesUnusedAxes) {
  navcraft_control::CmdVelSafetyGateRequest request;
  request.input_twist.linear.x = 3.0;
  request.input_twist.linear.y = 0.4;
  request.input_twist.angular.z = -2.5;
  request.max_linear_x_mps = 0.5;
  request.max_angular_z_radps = 1.2;
  request.zero_unused_axes = true;

  const auto decision = navcraft_control::EvaluateCmdVelSafetyGate(request);

  EXPECT_FALSE(decision.stopped());
  EXPECT_NEAR(decision.output_twist.linear.x, 0.5, 1e-9);
  EXPECT_NEAR(decision.output_twist.linear.y, 0.0, 1e-9);
  EXPECT_NEAR(decision.output_twist.angular.z, -1.2, 1e-9);
}

}  // namespace
