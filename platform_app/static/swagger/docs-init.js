/* Local Swagger UI bootstrap. Kept external so the platform CSP can stay
   "script-src 'self'" with no unsafe-inline exceptions. */
window.onload = function onLoad() {
  window.ui = SwaggerUIBundle({
    url: '/api/v1/openapi.json',
    dom_id: '#swagger-ui',
    deepLinking: true,
    presets: [SwaggerUIBundle.presets.apis, SwaggerUIStandalonePreset],
    layout: 'StandaloneLayout',
    requestInterceptor: function addCredentials(request) {
      request.credentials = 'same-origin';
      return request;
    }
  });
};
