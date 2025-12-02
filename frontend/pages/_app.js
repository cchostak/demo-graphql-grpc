import { ChakraProvider, extendTheme } from "@chakra-ui/react";
import "../styles/globals.css";

const theme = extendTheme({
  fonts: {
    heading: "'Space Grotesk', 'Segoe UI', system-ui, sans-serif",
    body: "'Space Grotesk', 'Segoe UI', system-ui, sans-serif",
  },
  colors: {
    brand: {
      50: "#e3f2ff",
      100: "#b8dcff",
      200: "#8cc5ff",
      300: "#5facff",
      400: "#3b94f5",
      500: "#1f7bdb",
      600: "#145fae",
      700: "#0b4581",
      800: "#042c55",
      900: "#00162b",
    },
  },
});

function MyApp({ Component, pageProps }) {
  return (
    <ChakraProvider theme={theme}>
      <Component {...pageProps} />
    </ChakraProvider>
  );
}

export default MyApp;
