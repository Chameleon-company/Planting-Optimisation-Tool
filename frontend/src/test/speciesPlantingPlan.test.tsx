import { it, expect, describe } from "vitest";
import { render, screen } from "@testing-library/react";

import SpeciesPlantingPlan from "@/components/recommendations/speciesPlantingPlan";
import {
  mockNoMix,
  mockSpeciesMix,
  mockNoVpaLinked,
} from "@/components/recommendations/speciesMixMock";
import UserEvent from "@testing-library/user-event";

describe("SpeciesPlantingPlan", () => {
  it("shows a message when the farm has no additional planting capacity", () => {
    render(<SpeciesPlantingPlan data={mockNoMix} />);

    expect(screen.getByText(mockNoMix.message)).toBeInTheDocument();
  });

  it("displays the planting plan and seedlings to collect", () => {
    render(<SpeciesPlantingPlan data={mockSpeciesMix} />);

    expect(screen.getAllByText("1,000").length).toBeGreaterThan(0);
    expect(screen.getByText("1,100")).toBeInTheDocument();
  });

  it("updates species distribution when a different mix is selected", async () => {
    const user = UserEvent.setup();

    render(<SpeciesPlantingPlan data={mockSpeciesMix} />);

    expect(screen.getAllByText("Species 7").length).toBeGreaterThan(0);

    await user.click(
      screen.getByRole("button", { name: /Mix 3: Best match only/i })
    );

    expect(screen.queryByText("Species 7")).not.toBeInTheDocument();

    await user.click(
      screen.getByRole("button", { name: /Mix 2: More species/i })
    );

    expect(screen.getAllByText("Species 7").length).toBeGreaterThan(0);
  });

  it("displays the planting plan when fewer species are available", () => {
    const fewSpeciesData = {
      ...mockSpeciesMix,
      trees_to_split: 240,
      seedlings_to_collect: 264,
      mixes: mockSpeciesMix.mixes.map(mix => ({
        ...mix,
        total: 240,
        species: [
          {
            ...mix.species[0],
            trees: 120,
          },
          {
            ...mix.species[1],
            trees: 120,
          },
        ],
      })),
      plant_with_care: [],
    };

    render(<SpeciesPlantingPlan data={fewSpeciesData} />);

    expect(screen.getAllByText("240").length).toBeGreaterThan(0);
    expect(screen.getByText("264")).toBeInTheDocument();
    expect(screen.getAllByText("Species 1").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Species 2").length).toBeGreaterThan(0);
    expect(screen.queryByText("Species 3")).not.toBeInTheDocument();
  });

  it("displays plant with care species and their reasons", () => {
    render(<SpeciesPlantingPlan data={mockSpeciesMix} />);

    expect(screen.getByText(/Plant with Care/i)).toBeInTheDocument();
    expect(screen.getByText("Species 12")).toBeInTheDocument();
    expect(
      screen.getByText("Programme limit at VPA level")
    ).toBeInTheDocument();
  });

  it("hides the plant with care section when no species are provided", () => {
    render(
      <SpeciesPlantingPlan
        data={{
          ...mockSpeciesMix,
          plant_with_care: [],
        }}
      />
    );

    expect(screen.queryByText(/Plant with Care/i)).not.toBeInTheDocument();
  });

  it("displays a message when no top fit species are available", () => {
    render(
      <SpeciesPlantingPlan
        data={{
          ...mockNoMix,
          reason: "no_top_fit_species",
          message: "No top fit species are available.",
        }}
      />
    );

    expect(
      screen.getByText("No top fit species are available.")
    ).toBeInTheDocument();
  });

  it("displays a message when no VPA species are available", () => {
    render(
      <SpeciesPlantingPlan
        data={{
          ...mockNoMix,
          reason: "no_vpa_species",
          message: "No species are grown by the VPA this season.",
        }}
      />
    );

    expect(
      screen.getByText("No species are grown by the VPA this season.")
    ).toBeInTheDocument();
  });

  it("displays the block planting spacing note", () => {
    render(<SpeciesPlantingPlan data={mockSpeciesMix} />);

    expect(screen.getByText(/3\s*[x×]\s*3\s*m/i)).toBeInTheDocument();
  });

  it("displays the planned trees basis", () => {
    render(<SpeciesPlantingPlan data={mockSpeciesMix} />);

    expect(
      screen.getByText("Based on the farmer's planned trees.")
    ).toBeInTheDocument();
  });

  it("displays the additional capacity basis", () => {
    render(
      <SpeciesPlantingPlan
        data={{
          ...mockSpeciesMix,
          basis: "additional_capacity",
        }}
      />
    );

    expect(
      screen.getByText("Based on the farm's additional planting capacity.")
    ).toBeInTheDocument();
  });

  it("displays the balanced mix by default", () => {
    render(<SpeciesPlantingPlan data={mockSpeciesMix} />);

    expect(
      screen.getByRole("button", { name: /Mix 1: Balanced/i })
    ).toHaveAttribute("aria-pressed", "true");

    expect(
      screen.getByRole("button", { name: /Mix 2: More species/i })
    ).toHaveAttribute("aria-pressed", "false");

    expect(
      screen.getByRole("button", { name: /Mix 3: Best match only/i })
    ).toHaveAttribute("aria-pressed", "false");
  });

  it("displays capacity and suitable species when no VPA is linked", () => {
    render(<SpeciesPlantingPlan data={mockNoVpaLinked} />);

    expect(
      screen.getByText("Additional planting capacity")
    ).toBeInTheDocument();

    expect(screen.getByText("1,500")).toBeInTheDocument();

    expect(screen.getByText(mockNoVpaLinked.message)).toBeInTheDocument();

    expect(screen.getByText("Suitable species")).toBeInTheDocument();
    expect(screen.getByText("Species 1")).toBeInTheDocument();
    expect(screen.getByText("Species 2")).toBeInTheDocument();
    expect(screen.getByText("97.0%")).toBeInTheDocument();
    expect(screen.getByText("94.0%")).toBeInTheDocument();
  });

  it("does not display mixes or seedlings when no VPA is linked", () => {
    render(<SpeciesPlantingPlan data={mockNoVpaLinked} />);

    expect(screen.queryByText(/Mix 1: Balanced/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Mix 2: More species/i)).not.toBeInTheDocument();
    expect(
      screen.queryByText(/Mix 3: Best match only/i)
    ).not.toBeInTheDocument();

    expect(screen.queryByText(/Seedlings to collect/i)).not.toBeInTheDocument();

    expect(screen.queryByText(/Seedling allocation/i)).not.toBeInTheDocument();
  });
});
