import { Canvas, useThree } from "@react-three/fiber";
import { Edges, Line, OrbitControls } from "@react-three/drei";
import { Component, useEffect } from "react";
import type { ReactNode } from "react";
import { Vector3 } from "three";
import type { Recording } from "./data";
import { sampleAt } from "./data";

class SceneBoundary extends Component<
  { children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? (
      <div className="empty-state">
        3D rendering is unavailable on this device. Recorded positions remain
        available in the telemetry view.
      </div>
    ) : (
      this.props.children
    );
  }
}
function View({ mode, position }: { mode: string; position: number[] }) {
  const { camera, invalidate } = useThree();
  useEffect(() => {
    camera.up.set(0, 0, 1);
    if (mode === "follow")
      camera.position.set(
        position[0] + 0.5,
        position[1] - 1.2,
        position[2] + 0.7,
      );
    else if (mode === "overhead") camera.position.set(0.8, -0.001, 3.8);
    else camera.position.set(2.8, -2.9, 2.1);
    camera.lookAt(
      new Vector3(
        mode === "follow" ? position[0] + 0.3 : 0.65,
        mode === "follow" ? position[1] : 0,
        mode === "follow" ? position[2] : 0.45,
      ),
    );
    camera.updateProjectionMatrix();
    invalidate();
  }, [camera, mode, invalidate, ...(mode === "follow" ? position : [0, 0, 0])]);
  return (
    <OrbitControls
      makeDefault
      enableDamping={false}
      minDistance={0.2}
      maxDistance={10}
      target={
        mode === "follow"
          ? ([position[0] + 0.3, position[1], position[2]] as [
              number,
              number,
              number,
            ])
          : [0.65, 0, 0.45]
      }
    />
  );
}
function Drone({
  position,
  quaternion,
}: {
  position: number[];
  quaternion: number[];
}) {
  const motors = [
    [-1, -1],
    [1, 1],
    [-1, 1],
    [1, -1],
  ];
  return (
    <group
      position={position as [number, number, number]}
      quaternion={quaternion as [number, number, number, number]}
    >
      <mesh>
        <boxGeometry args={[0.045, 0.033, 0.018]} />
        <meshStandardMaterial color="#b9d9db" metalness={0.6} roughness={0.3} />
        <Edges color="#f1ffff" />
      </mesh>
      {[Math.PI / 4, -Math.PI / 4].map((rotation) => (
        <mesh key={rotation} rotation={[0, 0, rotation]}>
          <boxGeometry args={[0.09, 0.006, 0.005]} />
          <meshStandardMaterial color="#365764" />
        </mesh>
      ))}
      {motors.map(([x, y], index) => (
        <group key={index} position={[x * 0.0281, y * 0.0281, 0]}>
          <mesh rotation={[Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[0.007, 0.007, 0.015, 12]} />
            <meshStandardMaterial color="#a7bdc8" />
          </mesh>
          <mesh position={[0, 0, 0.011]}>
            <ringGeometry args={[0.018, 0.0231, 28]} />
            <meshStandardMaterial
              color={index < 2 ? "#67ddd1" : "#dce7eb"}
              transparent
              opacity={0.8}
              side={2}
            />
          </mesh>
        </group>
      ))}
      <mesh position={[0.026, 0, 0]}>
        <boxGeometry args={[0.01, 0.013, 0.01]} />
        <meshStandardMaterial color="#64d8cc" emissive="#22594f" />
      </mesh>
    </group>
  );
}
export default function Scene({
  record,
  time,
  mode,
}: {
  record: Recording;
  time: number;
  mode: string;
}) {
  const flight = record.flight;
  if (!flight)
    return (
      <div className="fixture-stage">
        <span>CONTROLLED VISUAL FIXTURE</span>
        <strong>{record.title}</strong>
        <p>
          Fixed camera recording. Neural inference is synchronized to the
          rendered sensory input.
        </p>
        <div className="fixture-lattice" />
        <small>No flight trajectory exists for this fixture.</small>
      </div>
    );
  const frame = Math.max(0, sampleAt(flight.time_s, time));
  const box = flight.simulation_info.obstacle_scene?.box;
  return (
    <SceneBoundary>
      <Canvas
        camera={{
          position: [2.8, -2.9, 2.1],
          fov: 42,
          near: 0.01,
          far: 40,
          up: [0, 0, 1],
        }}
        dpr={[1, 1.5]}
        gl={{ antialias: true, alpha: false }}
        fallback={
          <div className="empty-state">
            WebGL is unavailable. Inspect the recorded telemetry below.
          </div>
        }
      >
        <color attach="background" args={["#0b171e"]} />
        <fog attach="fog" args={["#0b171e", 5, 12]} />
        <ambientLight intensity={1.6} />
        <directionalLight position={[2, -3, 6]} intensity={3} color="#b6e8ec" />
        <gridHelper
          args={[10, 40, "#28454c", "#182e38"]}
          rotation={[Math.PI / 2, 0, 0]}
          position={[0, 0, -0.005]}
        />
        <mesh position={[0, 0, -0.009]}>
          <planeGeometry args={[12, 12]} />
          <meshStandardMaterial color="#0d1c24" roughness={1} />
        </mesh>
        <Line
          points={flight.position.map((p) => p as [number, number, number])}
          color="#315e69"
          lineWidth={1}
        />
        <Line
          points={(frame === 0
            ? [flight.position[0], flight.position[0]]
            : flight.position.slice(0, frame + 1)
          ).map((p) => p as [number, number, number])}
          color="#6cd8cc"
          lineWidth={2}
        />
        {box && (
          <mesh position={box.center_xyz_m as [number, number, number]}>
            <boxGeometry
              args={
                box.half_extent_xyz_m.map((value) => value * 2) as [
                  number,
                  number,
                  number,
                ]
              }
            />
            <meshStandardMaterial
              color="#997747"
              transparent
              opacity={0.2}
              depthWrite={false}
            />
            <Edges color="#d4a36a" />
          </mesh>
        )}
        <Drone
          position={flight.position[frame]}
          quaternion={flight.quaternion[frame]}
        />
        <View mode={mode} position={flight.position[frame]} />
      </Canvas>
    </SceneBoundary>
  );
}
