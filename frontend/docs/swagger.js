SwaggerUIBundle({
  dom_id: "#swagger-ui",
  urls: [
    { name: "Monolith", url: "/api/monolith/openapi.json" },
    { name: "Orders", url: "/api/orders/openapi.json" },
    { name: "Inventory", url: "/api/inventory/openapi.json" },
  ],
  layout: "StandaloneLayout",
  presets: [SwaggerUIBundle.presets.apis, SwaggerUIStandalonePreset],
  deepLinking: true,
  validatorUrl: null,
});
