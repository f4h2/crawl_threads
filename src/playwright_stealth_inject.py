async def _inject_complete_stealth(page, profile_name: str):
    """Complete stealth injection for Cloudflare bypass"""
    await page.add_init_script(
        """
        // === EXISTING CODE (keep your current code) ===
        // === NEW: deterministic random by SEED
        let SEED = 123456;   // đổi mỗi profile, giữ cố định suốt phiên
        function rand255() {{ SEED = (SEED * 9301 + 49297) % 233280; return SEED % 255; }}

        // permissions.query phải trả granted cho notifications
        const originalPerm = navigator.permissions.query.bind(navigator.permissions);
        navigator.permissions.query = (p) =>
          p.name === 'notifications'
            ? Promise.resolve({ state: 'granted' })
            : originalPerm(p);

        // 1. Remove webdriver traces
        Object.defineProperty(navigator, 'webdriver', {{
            get: () => undefined,
        }});
        delete navigator.__proto__.webdriver;

        // Remove automation flags
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Array;
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Promise;
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Symbol;
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_JSON;
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Object;
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Proxy;

        // === CRITICAL ADDITIONS FOR CLOUDFLARE ===

        // 2. Canvas fingerprinting protection
        const getContext = HTMLCanvasElement.prototype.getContext;
        HTMLCanvasElement.prototype.getContext = function(a, b) {{
            const context = getContext.call(this, a, b);

            if (a === '2d') {{
                // Modify canvas rendering to avoid fingerprinting
                const originalImageData = context.getImageData;
                context.getImageData = function() {{
                    const imageData = originalImageData.apply(this, arguments);
                    // Add subtle noise to break fingerprinting
                    const data = imageData.data;
                    for (let i = 0; i < data.length; i += 4) {{
                        data[i] = Math.min(255, data[i] + Math.floor(rand255() * 3) - 1);
                        data[i + 1] = Math.min(255, data[i + 1] + Math.floor(rand255() * 3) - 1);
                        data[i + 2] = Math.min(255, data[i + 2] + Math.floor(rand255() * 3) - 1);
                    }}
                    return imageData;
                }};

                const originalToDataURL = context.canvas.toDataURL;
                context.canvas.toDataURL = function() {{
                    // Randomize canvas output
                    const args = Array.prototype.slice.call(arguments);
                    return originalToDataURL.apply(this, args).replace(/^data:image\/png;base64,/,
                        'data:image/png;base64,' + btoa(String.fromCharCode(...new Uint8Array(Math.floor(rand255() * 10) + 1))).slice(0, 4));
                }};
            }}

            return context;
        }};

        // 3. WebGL fingerprinting protection
        const getParameter = WebGLRenderingContext.prototype.getParameter;
        WebGLRenderingContext.prototype.getParameter = function(parameter) {{
            // Spoof common WebGL parameters
            const spoofed = {{
                37445: 'Intel Inc.',
                37446: 'Intel(R) HD Graphics 620',
                35724: 'WebGL 1.0 (OpenGL ES 2.0 Chromium)',
                7936: 'WebKit',
                7937: 'WebKit WebGL',
                35738: 'WebGL GLSL ES 1.0 (OpenGL ES GLSL ES 1.0 Chromium)'
            }};

            return spoofed[parameter] || getParameter.call(this, parameter);
        }};

        // 4. Audio fingerprinting protection
        const AudioContext = window.AudioContext || window.webkitAudioContext;
        if (AudioContext) {{
            const originalCreateAnalyser = AudioContext.prototype.createAnalyser;
            AudioContext.prototype.createAnalyser = function() {{
                const analyser = originalCreateAnalyser.call(this);
                const originalGetFloatFrequencyData = analyser.getFloatFrequencyData;

                analyser.getFloatFrequencyData = function(array) {{
                    originalGetFloatFrequencyData.call(this, array);
                    // Add noise to audio fingerprint
                    for (let i = 0; i < array.length; i++) {{
                        array[i] += (rand255() - 0.5) * 0.001;
                    }}
                    return array;
                }};

                return analyser;
            }};
        }}

        // 5. Screen and viewport spoofing
        Object.defineProperties(screen, {{
            width: {{ get: () => 1920 }},
            height: {{ get: () => 1080 }},
            availWidth: {{ get: () => 1920 }},
            availHeight: {{ get: () => 1040 }},
            colorDepth: {{ get: () => 24 }},
            pixelDepth: {{ get: () => 24 }}
        }});

        // 6. Timezone consistency
        Date.prototype.getTimezoneOffset = function() {{
            return -420; // UTC+7 (Vietnam)
        }};

        // 7. Hardware concurrency
        Object.defineProperty(navigator, 'hardwareConcurrency', {{
            get: () => 8
        }});

        // 8. Device memory
        Object.defineProperty(navigator, 'deviceMemory', {{
            get: () => 8
        }});

        // 9. Platform consistency
        Object.defineProperty(navigator, 'platform', {{
            get: () => 'Win32'
        }});

        // 10. Mouse/Touch behavior simulation
        let lastMouseMove = 0;
        let mousePattern = [];

        const originalAddEventListener = EventTarget.prototype.addEventListener;
        EventTarget.prototype.addEventListener = function(type, listener, options) {{
            if (type === 'mousemove') {{
                const wrappedListener = function(event) {{
                    const now = Date.now();
                    if (now - lastMouseMove > 16) {{ // ~60fps
                        mousePattern.push({{
                            x: event.clientX,
                            y: event.clientY,
                            time: now
                        }});

                        if (mousePattern.length > 100) {{
                            mousePattern = mousePattern.slice(-50);
                        }}

                        lastMouseMove = now;
                    }}
                    return listener.call(this, event);
                }};
                return originalAddEventListener.call(this, type, wrappedListener, options);
            }}
            return originalAddEventListener.call(this, type, listener, options);
        }};

        // 11. Performance API spoofing
        if (window.performance && window.performance.getEntriesByType) {{
            const originalGetEntriesByType = window.performance.getEntriesByType;
            window.performance.getEntriesByType = function(type) {{
                const entries = originalGetEntriesByType.call(this, type);
                // Add slight randomization to timing data
                return entries.map(entry => ({{
                    ...entry,
                    duration: entry.duration + (rand255() - 0.5) * 2,
                    startTime: entry.startTime + (rand255() - 0.5) * 1
                }}));
            }};
        }}

        // 12. Memory usage spoofing
        if (window.performance && window.performance.memory) {{
            Object.defineProperties(window.performance.memory, {{
                jsHeapSizeLimit: {{ get: () => 2172649472 + Math.floor(rand255() * 1000000) }},
                totalJSHeapSize: {{ get: () => 1572649472 + Math.floor(rand255() * 100000) }},
                usedJSHeapSize: {{ get: () => 1172649472 + Math.floor(rand255() * 50000) }}
            }});
        }}

        // 13. Network timing randomization
        if (window.PerformanceNavigationTiming) {{
            const originalToJSON = PerformanceNavigationTiming.prototype.toJSON;
            PerformanceNavigationTiming.prototype.toJSON = function() {{
                const json = originalToJSON.call(this);
                // Add realistic variance to timing
                Object.keys(json).forEach(key => {{
                    if (typeof json[key] === 'number' && json[key] > 0) {{
                        json[key] += (rand255() - 0.5) * 10;
                    }}
                }});
                return json;
            }};
        }}

        // 14. Error suppression for automation detection
        const originalError = window.onerror;
        window.onerror = function(message, source, lineno, colno, error) {{
            if (message && (
                message.includes('automation') ||
                message.includes('webdriver') ||
                message.includes('playwright') ||
                message.includes('phantom')
            )) {{
                return true; // Suppress error
            }}
            return originalError ? originalError.apply(this, arguments) : false;
        }};

        // 15. Request interceptor for header consistency
        console.log('🛡️ Complete Cloudflare bypass loaded for: {profile_name}');
    """
    )
