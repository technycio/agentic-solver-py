import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { Elements } from "@stripe/react-stripe-js";
import { loadStripe } from "@stripe/stripe-js";

import App from "./App.tsx";

const stripePromise = loadStripe("pk_test_123"); // Replace with your publishable key

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Elements
      stripe={stripePromise}
      options={{ clientSecret: "pi_client_secret_..." }}
    >
      <App />
    </Elements>
  </StrictMode>
);
