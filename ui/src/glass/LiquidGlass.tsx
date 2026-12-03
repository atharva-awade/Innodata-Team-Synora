import { type CSSProperties, type ReactNode, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { glassMaps, supportsRefraction } from "./displacement";

type Props = {
  children?: ReactNode;
  className?: string;
  style?: CSSProperties;
  radius: number;
  bezel?: number;
  /** Fixed size skips measuring; use it for elements that move but never resize. */
  size?: { width: number; height: number };
  tint?: string;
  /** Spread of the colour fringe at the rim, in px of extra displacement. */
  dispersion?: number;
  as?: "div" | "nav" | "span";
};

/**
 * A slab of glass that refracts whatever is painted behind it.
 *
 * Chromium renders the refraction through an SVG filter used as a backdrop filter.
 * Other browsers, and anyone who asked for reduced transparency, get a frosted
 * surface with the same rim light, so the layout and contrast never change.
 */
export function LiquidGlass({
  children,
  className = "",
  style,
  radius,
  bezel = 14,
  size,
  tint = "rgb(255 255 255 / 0.28)",
  dispersion = 1.5,
  as: Tag = "div",
}: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const [measured, setMeasured] = useState<{ width: number; height: number } | null>(size ?? null);
  const id = useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const refract = useMemo(supportsRefraction, []);

  useLayoutEffect(() => {
    if (size || !ref.current) return;
    const element = ref.current;
    const update = () => {
      // Layout size, not the bounding box: an entrance animation that scales the glass
      // would otherwise bake the shrunken size into its refraction map.
      const box = { width: element.offsetWidth, height: element.offsetHeight };
      setMeasured((previous) =>
        previous && Math.round(previous.width) === Math.round(box.width) && Math.round(previous.height) === Math.round(box.height)
          ? previous
          : box,
      );
    };
    update();
    const observer = new ResizeObserver(update);
    observer.observe(element);
    return () => observer.disconnect();
  }, [size]);

  const dims = size ?? measured;
  const maps = useMemo(
    () => (refract && dims ? glassMaps({ width: dims.width, height: dims.height, radius, bezel }) : null),
    [refract, dims?.width, dims?.height, radius, bezel],
  );

  const rim =
    "inset 0 1px 0.5px rgb(255 255 255 / 0.9), inset 0 -1px 1px rgb(255 255 255 / 0.35), inset 0 0 0 0.5px rgb(255 255 255 / 0.55)";
  const surfaceStyle: CSSProperties = {
    borderRadius: radius,
    background: tint,
    boxShadow: `${rim}, 0 0 0 0.5px rgb(13 16 21 / 0.10), 0 1px 2px rgb(13 16 21 / 0.06), 0 14px 40px -14px rgb(13 16 21 / 0.28)`,
    backdropFilter: maps ? `url(#${id})` : "blur(16px) saturate(170%)",
    WebkitBackdropFilter: maps ? undefined : "blur(16px) saturate(170%)",
    ...style,
  };

  return (
    <Tag ref={ref as never} className={`relative isolate ${className}`} style={surfaceStyle}>
      {maps && dims && (
        <svg aria-hidden width="0" height="0" style={{ position: "absolute" }} colorInterpolationFilters="sRGB">
          <filter id={id} x="0" y="0" width={dims.width} height={dims.height} filterUnits="userSpaceOnUse" primitiveUnits="userSpaceOnUse">
            <feGaussianBlur in="SourceGraphic" stdDeviation="0.6" result="soft" />
            <feImage href={maps.displacement} x="0" y="0" width={dims.width} height={dims.height} preserveAspectRatio="none" result="map" />
            {/* Three passes with slightly different strength give the rim its colour fringe. */}
            <feDisplacementMap in="soft" in2="map" scale={maps.scale + dispersion} xChannelSelector="R" yChannelSelector="G" result="dispR" />
            <feColorMatrix in="dispR" type="matrix" values="1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0" result="r" />
            <feDisplacementMap in="soft" in2="map" scale={maps.scale} xChannelSelector="R" yChannelSelector="G" result="dispG" />
            <feColorMatrix in="dispG" type="matrix" values="0 0 0 0 0  0 1 0 0 0  0 0 0 0 0  0 0 0 1 0" result="g" />
            <feDisplacementMap in="soft" in2="map" scale={maps.scale - dispersion} xChannelSelector="R" yChannelSelector="G" result="dispB" />
            <feColorMatrix in="dispB" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 1 0 0  0 0 0 1 0" result="b" />
            <feBlend in="r" in2="g" mode="screen" result="rg" />
            <feBlend in="rg" in2="b" mode="screen" result="rgb" />
            <feColorMatrix in="rgb" type="saturate" values="1.35" result="vivid" />
            <feImage href={maps.specular} x="0" y="0" width={dims.width} height={dims.height} preserveAspectRatio="none" result="spec" />
            <feComposite in="spec" in2="vivid" operator="over" />
          </filter>
        </svg>
      )}
      {children}
    </Tag>
  );
}
