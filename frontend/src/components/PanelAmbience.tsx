import { AuroraBackground } from "./bits/AuroraBackground";
import { TechAmbience } from "./bits/TechAmbience";
import { FloatingBackground } from "./FloatingBackground";

export function PanelAmbience() {
  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0 animate-fade-in">
      <FloatingBackground theme="auto" transparent shapeCount={10} />
      <AuroraBackground />
      <TechAmbience />
    </div>
  );
}
