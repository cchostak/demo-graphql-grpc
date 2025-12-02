import { gql, request } from "graphql-request";
import { useEffect, useMemo, useState } from "react";
import {
  Badge,
  Box,
  Button,
  Container,
  Flex,
  Heading,
  HStack,
  Input,
  NumberInput,
  NumberInputField,
  SimpleGrid,
  Stack,
  Text,
  VStack,
} from "@chakra-ui/react";

const endpoint =
  process.env.NEXT_PUBLIC_GRAPHQL_URL || "http://localhost:8080/graphql";
const productsApi =
  process.env.NEXT_PUBLIC_PRODUCTS_API || "http://localhost:8001";

const DASHBOARD_QUERY = gql`
  query Dashboard {
    products {
      id
      name
      description
      price
    }
    customers {
      id
      name
      email
    }
    invoices {
      id
      total
      customerId
      customer {
        id
        name
        email
      }
      items {
        productId
        quantity
        product {
          id
          name
          price
        }
      }
    }
  }
`;

export default function Home() {
  const [payload, setPayload] = useState({
    products: [],
    customers: [],
    invoices: [],
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState(null);
  const [draft, setDraft] = useState({
    id: "",
    name: "",
    description: "",
    price: "0",
  });
  const [editingId, setEditingId] = useState(null);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await request(endpoint, DASHBOARD_QUERY);
      setPayload(response);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const resetDraft = () =>
    setDraft({ id: "", name: "", description: "", price: "0" });

  const handleEdit = (product) => {
    setEditingId(product.id);
    setDraft({
      id: product.id,
      name: product.name,
      description: product.description,
      price: String(product.price),
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const handleDelete = async (id) => {
    setSaveError(null);
    setSaving(true);
    try {
      const res = await fetch(`${productsApi}/products/${id}`, {
        method: "DELETE",
      });
      if (!res.ok) throw new Error(`Delete failed (${res.status})`);
      if (editingId === id) {
        setEditingId(null);
        resetDraft();
      }
      await fetchData();
    } catch (err) {
      setSaveError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleSubmit = async () => {
    setSaveError(null);
    setSaving(true);
    const payloadBody = {
      id: draft.id.trim(),
      name: draft.name.trim(),
      description: draft.description.trim(),
      price: parseFloat(draft.price || "0"),
    };
    const url =
      editingId === null
        ? `${productsApi}/products`
        : `${productsApi}/products/${editingId}`;
    const method = editingId === null ? "POST" : "PUT";
    try {
      const res = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payloadBody),
      });
      if (!res.ok) {
        const errText = await res.text();
        throw new Error(`Save failed (${res.status}): ${errText}`);
      }
      setEditingId(null);
      resetDraft();
      await fetchData();
    } catch (err) {
      setSaveError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const totalRevenue = useMemo(
    () => payload.invoices.reduce((sum, invoice) => sum + invoice.total, 0),
    [payload.invoices]
  );

  return (
    <Box minH="100vh" bgGradient="linear(to-br, #f8fafc, #eef2ff)">
      <Container maxW="7xl" py={14}>
        <Stack spacing={10}>
          <Flex
            bg="white"
            p={8}
            borderRadius="2xl"
            border="1px solid #e2e8f0"
            boxShadow="0 16px 40px rgba(15, 23, 42, 0.1)"
            align="center"
            justify="space-between"
            direction={{ base: "column", md: "row" }}
            gap={6}
          >
            <Stack spacing={3}>
              <Badge colorScheme="blue" width="fit-content" px={3} py={1} borderRadius="md">
                GraphQL + gRPC demo
              </Badge>
              <Heading size="xl">
                Federated data from Products, Customers, and Invoices
              </Heading>
              <Text fontSize="lg" color="gray.600" maxW="3xl">
                The gateway composes data from three Python FastAPI gRPC microservices and
                exposes a unified GraphQL API consumed by this Next.js + Chakra UI dashboard.
              </Text>
            </Stack>
            <Box
              px={6}
              py={4}
              bg="linear-gradient(135deg, #1f7bdb, #5facff)"
              borderRadius="xl"
              color="white"
              minW="260px"
              textAlign="center"
            >
              <Text fontWeight="medium" opacity={0.85}>
                Total revenue (demo)
              </Text>
              <Heading size="lg" mt={2}>
                ${totalRevenue.toFixed(2)}
              </Heading>
            </Box>
          </Flex>

          <Flex
            bg="white"
            p={6}
            borderRadius="xl"
            border="1px solid #e2e8f0"
            boxShadow="0 12px 30px rgba(15, 23, 42, 0.08)"
            direction="column"
            gap={4}
          >
            <Heading size="md">
              {editingId ? "Update product" : "Create product"}
            </Heading>
            <Stack direction={{ base: "column", md: "row" }} spacing={4}>
              <Input
                placeholder="id (e.g. p10)"
                value={draft.id}
                onChange={(e) => setDraft((d) => ({ ...d, id: e.target.value }))}
                isDisabled={editingId !== null}
              />
              <Input
                placeholder="name"
                value={draft.name}
                onChange={(e) => setDraft((d) => ({ ...d, name: e.target.value }))}
              />
              <Input
                placeholder="description"
                value={draft.description}
                onChange={(e) => setDraft((d) => ({ ...d, description: e.target.value }))}
              />
              <NumberInput
                min={0}
                value={draft.price}
                onChange={(val) => setDraft((d) => ({ ...d, price: val }))}
                precision={2}
                step={0.5}
              >
                <NumberInputField placeholder="price" />
              </NumberInput>
            </Stack>
            <HStack spacing={3}>
              <Button
                colorScheme="blue"
                onClick={handleSubmit}
                isLoading={saving}
                isDisabled={!draft.id || !draft.name}
              >
                {editingId ? "Update" : "Create"}
              </Button>
              <Button
                variant="ghost"
                onClick={() => {
                  setEditingId(null);
                  resetDraft();
                  setSaveError(null);
                }}
              >
                Reset
              </Button>
            </HStack>
            {saveError && (
              <Text color="red.600" fontSize="sm">
                {saveError}
              </Text>
            )}
          </Flex>

          {loading && (
            <Box
              p={6}
              border="1px dashed #cbd5e1"
              borderRadius="lg"
              textAlign="center"
              color="gray.700"
            >
              Loading data from the gateway...
            </Box>
          )}

          {error && (
            <Box
              p={6}
              border="1px solid rgba(255,80,80,0.4)"
              borderRadius="lg"
              bg="rgba(255,80,80,0.08)"
              color="red.700"
            >
              Failed to load data: {error}
            </Box>
          )}

          {!loading && !error && (
            <Stack spacing={8}>
              <SectionHeading title="Products" subtitle="Catalog served via gRPC" />
              <SimpleGrid columns={{ base: 1, sm: 2, md: 3 }} spacing={6}>
                {payload.products.map((product) => (
                  <Card key={product.id}>
                    <Stack spacing={2}>
                      <Heading size="md">{product.name}</Heading>
                      <Text color="gray.600">{product.description}</Text>
                      <Text fontWeight="bold">${product.price.toFixed(2)}</Text>
                      <HStack spacing={3} pt={2}>
                        <Button
                          size="sm"
                          onClick={() => handleEdit(product)}
                          variant="outline"
                          colorScheme="blue"
                        >
                          Edit
                        </Button>
                        <Button
                          size="sm"
                          colorScheme="red"
                          variant="ghost"
                          onClick={() => handleDelete(product.id)}
                          isLoading={saving && editingId === product.id}
                        >
                          Delete
                        </Button>
                      </HStack>
                    </Stack>
                  </Card>
                ))}
              </SimpleGrid>

              <SectionHeading title="Customers" subtitle="Identity data over gRPC" />
              <SimpleGrid columns={{ base: 1, sm: 2, md: 3 }} spacing={6}>
                {payload.customers.map((customer) => (
                  <Card key={customer.id}>
                    <Heading size="md">{customer.name}</Heading>
                    <Text color="gray.600" mt={2}>
                      {customer.email}
                    </Text>
                    <Badge mt={4} colorScheme="green" width="fit-content">
                      Active
                    </Badge>
                  </Card>
                ))}
              </SimpleGrid>

              <SectionHeading
                title="Invoices"
                subtitle="Gateway composes customer + product details"
              />
              <Stack spacing={6}>
                {payload.invoices.map((invoice) => (
                  <Card key={invoice.id}>
                    <Flex
                      direction={{ base: "column", md: "row" }}
                      justify="space-between"
                      gap={3}
                    >
                      <Stack spacing={1}>
                        <Heading size="md">Invoice {invoice.id}</Heading>
                        <Text color="gray.600">
                          Customer: {invoice.customer?.name || "Unknown"}
                        </Text>
                      </Stack>
                      <Badge
                        alignSelf={{ base: "flex-start", md: "center" }}
                        colorScheme="blue"
                        fontSize="lg"
                      >
                        ${invoice.total.toFixed(2)}
                      </Badge>
                    </Flex>
                    <VStack align="stretch" spacing={3} mt={4}>
                      {invoice.items.map((item, idx) => (
                        <Flex
                          key={`${invoice.id}-${idx}`}
                          justify="space-between"
                          align="center"
                          bg="gray.50"
                          borderRadius="md"
                          p={3}
                        >
                          <Box>
                            <Text fontWeight="semibold">
                              {item.product?.name || item.productId}
                            </Text>
                            <Text fontSize="sm" color="gray.400">
                              Qty {item.quantity}
                            </Text>
                          </Box>
                          <Text fontWeight="bold">
                            ${((item.product?.price || 0) * item.quantity).toFixed(2)}
                          </Text>
                        </Flex>
                      ))}
                    </VStack>
                  </Card>
                ))}
              </Stack>
            </Stack>
          )}
        </Stack>
      </Container>
    </Box>
  );
}

function SectionHeading({ title, subtitle }) {
  return (
    <Stack spacing={1}>
      <Heading size="lg">{title}</Heading>
      <Text color="gray.200">{subtitle}</Text>
    </Stack>
  );
}

function Card({ children }) {
  return (
    <Box
      p={5}
      borderRadius="xl"
      bg="white"
      border="1px solid #e2e8f0"
      boxShadow="0 10px 30px rgba(15, 23, 42, 0.08)"
    >
      {children}
    </Box>
  );
}
