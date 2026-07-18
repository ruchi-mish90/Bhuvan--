import { useRef, useMemo, Suspense } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import * as THREE from 'three';

function Globe() {
  const meshRef = useRef<THREE.Mesh>(null);
  const cloudRef = useRef<THREE.Mesh>(null);
  const ringRef = useRef<THREE.Group>(null);

  // Procedural "earth-like" texture: dark ocean with cyan landmass glow bands, no external assets needed.
  const oceanMat = useMemo(
    () =>
      new THREE.MeshStandardMaterial({
        color: new THREE.Color('#0A2A3A'),
        emissive: new THREE.Color('#04101A'),
        roughness: 0.65,
        metalness: 0.15,
      }),
    []
  );

  useFrame((_, delta) => {
    if (meshRef.current) meshRef.current.rotation.y += delta * 0.12;
    if (cloudRef.current) cloudRef.current.rotation.y += delta * 0.18;
    if (ringRef.current) ringRef.current.rotation.z += delta * 0.05;
  });

  // Marker for India roughly at lat 22, lng 79 converted to sphere coords
  const indiaMarker = useMemo(() => {
    const lat = (22 * Math.PI) / 180;
    const lng = (79 * Math.PI) / 180;
    const r = 1.52;
    return new THREE.Vector3(r * Math.cos(lat) * Math.cos(lng), r * Math.sin(lat), r * Math.cos(lat) * Math.sin(lng));
  }, []);

  return (
    <group>
      <mesh ref={meshRef} material={oceanMat}>
        <sphereGeometry args={[1.5, 64, 64]} />
      </mesh>

      {/* wireframe overlay for tech look */}
      <mesh rotation={[0, 0.4, 0]}>
        <sphereGeometry args={[1.51, 24, 24]} />
        <meshBasicMaterial color="#00D9FF" wireframe transparent opacity={0.08} />
      </mesh>

      {/* atmospheric glow */}
      <mesh ref={cloudRef}>
        <sphereGeometry args={[1.58, 32, 32]} />
        <meshBasicMaterial color="#00D9FF" transparent opacity={0.05} side={THREE.BackSide} />
      </mesh>

      {/* India marker pulse */}
      <mesh position={indiaMarker}>
        <sphereGeometry args={[0.035, 16, 16]} />
        <meshBasicMaterial color="#FF6B35" />
      </mesh>

      {/* orbital rings (satellite tracking HUD) */}
      <group ref={ringRef}>
        <mesh rotation={[Math.PI / 2.4, 0, 0]}>
          <torusGeometry args={[2.1, 0.004, 8, 128]} />
          <meshBasicMaterial color="#00D9FF" transparent opacity={0.35} />
        </mesh>
        <mesh rotation={[Math.PI / 2.4, 0.6, 0]}>
          <torusGeometry args={[2.35, 0.003, 8, 128]} />
          <meshBasicMaterial color="#FF6B35" transparent opacity={0.25} />
        </mesh>
      </group>
    </group>
  );
}

export default function IndiaEarth() {
  return (
    <div className="h-full w-full">
      <Canvas camera={{ position: [0, 0.4, 4.2], fov: 42 }} dpr={[1, 1.6]}>
        <Suspense fallback={null}>
          <ambientLight intensity={0.6} />
          <directionalLight position={[4, 2, 3]} intensity={1.4} color="#FFE8D6" />
          <pointLight position={[-4, -2, -3]} intensity={0.4} color="#00D9FF" />
          <Globe />
        </Suspense>
      </Canvas>
    </div>
  );
}
