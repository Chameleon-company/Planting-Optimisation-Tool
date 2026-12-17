import { describe, expect, it } from "vitest";
import { render, screen, within } from "@testing-library/react";
import {
  CalculatorResult,
  CalculatorAggregate,
} from "../components/calculator/calculatorResult";
import type { FarmEstimationResult } from "../hooks/useCalculator";

describe("Calculator slope-loss statistics", () => {
  const farm: FarmEstimationResult = {
    farm_id: 1,
    status: "success",
    pre_slope_count: 150,
    aligned_count: 120,
    additional_sapling_count: 100,
    optimal_angle: 45,
  };

  it("displays positions lost due to slope for one farm", () => {
    render(<CalculatorResult result={farm} />);

    const label = screen.getByText("Positions Lost Due to Slope");
    const row = label.closest(".calc-result-item");

    expect(row).not.toBeNull();
    expect(within(row as HTMLElement).getByText("30")).toBeInTheDocument();
  });

  it("shows a dash when counts are unavailable", () => {
    render(
      <CalculatorResult
        result={{
          ...farm,
          pre_slope_count: null,
        }}
      />
    );

    const label = screen.getByText("Positions Lost Due to Slope");
    const row = label.closest(".calc-result-item");

    expect(row).not.toBeNull();
    expect(within(row as HTMLElement).getByText("-")).toBeInTheDocument();
  });

  it("calculates the total slope loss across multiple farms", () => {
    render(
      <CalculatorAggregate
        results={[
          farm,
          {
            ...farm,
            farm_id: 2,
            pre_slope_count: 100,
            aligned_count: 80,
          },
        ]}
      />
    );

    const label = screen.getByText("Positions Lost Due to Slope");
    const row = label.closest(".calc-result-item");

    expect(row).not.toBeNull();
    expect(within(row as HTMLElement).getByText("50")).toBeInTheDocument();
  });
});
