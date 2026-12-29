// @vitest-environment jsdom

import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";

// Page to test
import HomePage from "../pages/HomePage";

describe("HomePage", () => {
  it("renders homepage content correctly", () => {
    render(
      <BrowserRouter>
        <HomePage />
      </BrowserRouter>
    );

    // Check key UI text exists
    expect(
      screen.getAllByText(/Agroforestry Recommendations/i).length
    ).toBeGreaterThan(0);
    expect(
      screen.getAllByText(/Sapling Estimation Calculator/i).length
    ).toBeGreaterThan(0);
    expect(screen.getAllByText(/Species Information/i).length).toBeGreaterThan(
      0
    );
  });
  it("renders partner logos and links correctly", () => {
    render(
      <BrowserRouter>
        <HomePage />
      </BrowserRouter>
    );

    expect(
      screen.getByRole("heading", { name: "Our Partners" })
    ).toBeInTheDocument();

    const xpandLogo = screen.getByRole("img", {
      name: "xPand Foundation",
    });

    expect(xpandLogo).toHaveAttribute("src", "/assets/images/xPand_logo.png");

    expect(xpandLogo.closest("a")).toHaveAttribute(
      "href",
      "https://xpand.net.au/"
    );

    const raiMatakLogo = screen.getByRole("img", {
      name: "Rai Matak",
    });

    expect(raiMatakLogo).toHaveAttribute("src", "/assets/images/rai-matak.svg");

    expect(raiMatakLogo.closest("a")).toHaveAttribute(
      "href",
      "https://www.raimatak.org/"
    );
  });
});
