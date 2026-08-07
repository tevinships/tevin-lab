import { type CommandType, type RouteTarget } from "../domain/commandTypes";

export interface RobotRow {
  target: RouteTarget;
  robotName: string;
  routeName: string;
}

/** Demo fleet used by the Operator Console. */
export const ROBOTS: RobotRow[] = [
  {
    robotName: "Rover R-101",
    routeName: "North Loop",
    target: { fleetId: "fleet-west", routeId: "route-north-loop", robotId: "R-101" },
  },
  {
    robotName: "Rover R-204",
    routeName: "Dock Transfer",
    target: { fleetId: "fleet-west", routeId: "route-dock-transfer", robotId: "R-204" },
  },
  {
    robotName: "Rover R-337",
    routeName: "Yard Sweep",
    target: { fleetId: "fleet-east", routeId: "route-yard-sweep", robotId: "R-337" },
  },
];

export const COMMAND_ORDER: CommandType[] = ["reroute", "pause", "resume", "return_to_base"];
