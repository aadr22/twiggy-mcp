import { afterEach, describe, expect, it, vi } from "vitest";
import { currentWeather, readWeather, weatherLine } from "../weather";

const body = (temperature_2m: number, weather_code: number) => ({ current: { temperature_2m, weather_code } });
afterEach(() => vi.unstubAllGlobals());

describe("weather", () => {
  it("sorts readings into rain, hot, cool and mild", () => {
    expect(readWeather(body(27.6, 61))).toEqual({ tempC: 28, kind: "rain" });
    expect(readWeather(body(35, 1))?.kind).toBe("hot");
    expect(readWeather(body(12, 0))?.kind).toBe("cool");
    expect(readWeather(body(25, 3))?.kind).toBe("mild");
    expect(readWeather({ current: { temperature_2m: "hot" } })).toBeNull();
  });
  it("sends only the city centre, and asks once per city", async () => {
    const get = vi.fn(async (url: string) => (url ? Response.json(body(30, 0)) : Response.error()));
    vi.stubGlobal("fetch", get);
    await currentWeather("Pune");
    await currentWeather("pune ");
    expect(get).toHaveBeenCalledTimes(1);
    expect(get.mock.calls[0][0]).toContain("latitude=18.52&longitude=73.86");
  });
  it("carries on without weather when the service is down or the city is unknown", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new Error("down"); }));
    expect(await currentWeather("Chennai")).toBeNull();
    expect(await currentWeather("Atlantis")).toBeNull();
    expect(weatherLine("Chennai", null)).toBe("");
  });
});
