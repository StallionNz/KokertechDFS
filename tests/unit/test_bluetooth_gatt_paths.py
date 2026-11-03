"""Deterministic coverage for BLE GATT operations."""

from unittest.mock import AsyncMock, MagicMock, patch

from dfs.modules.exploitation.bluetooth.gatt import GATTClient, GATTProperty

ADDRESS = "00:11:22:33:44:55"
UUID = "00002a00-0000-1000-8000-00805f9b34fb"


async def test_missing_bleak_is_a_named_failure_not_a_connection() -> None:
    """A host without ``bleak`` has no BLE connection and no service table.

    This path used to answer ``success=True`` with ``metadata={"simulated": True}``
    and then fill ``services`` from ``_get_simulated_services()``, so a report
    showed a connected device with a service table belonging to no device.
    """
    client = GATTClient()
    with patch.dict("sys.modules", {"bleak": None}):
        connected = await client.connect(ADDRESS)

    assert connected.success is False
    assert "bleak" in (connected.error or "")
    assert "simulated" not in connected.metadata
    assert client.is_connected is False
    assert await client.discover_services() == []


async def test_no_client_refuses_the_operations_it_cannot_perform() -> None:
    """With no BLE backend the read and the write never happened.

    They must not report invented bytes or a write: simulated is a label, not a
    result.
    """
    client = GATTClient()
    client._connected = True
    client._current_device = ADDRESS

    read = await client.read_characteristic(UUID)
    assert read.success is False
    assert "nothing was read" in str(read.error)
    assert read.value is None
    write = await client.write_characteristic(UUID, b"value")
    assert write.success is False
    assert "nothing was written" in str(write.error)

    callback = MagicMock()
    assert (await client.start_notification(UUID, callback)).success is True
    assert (await client.stop_notification(UUID)).success is True
    assert (await client.disconnect()).success is True
    assert client.is_connected is False


async def test_gatt_not_connected_operations_are_explicit() -> None:
    client = GATTClient()
    assert await client.discover_services() == []
    for operation in (
        client.read_characteristic(UUID),
        client.write_characteristic(UUID, b"x"),
        client.start_notification(UUID, MagicMock()),
        client.stop_notification(UUID),
        client.disconnect(),
    ):
        result = await operation
        assert result.success is False
        assert "connected" in result.error


async def test_mocked_client_services_read_write_and_notifications() -> None:
    client = GATTClient()
    backend = MagicMock()
    backend.connect = AsyncMock()
    backend.disconnect = AsyncMock()
    backend.read_gatt_char = AsyncMock(return_value=bytearray(b"read"))
    backend.write_gatt_char = AsyncMock()
    backend.start_notify = AsyncMock()
    backend.stop_notify = AsyncMock()

    class Characteristic:
        uuid = UUID
        handle = 2
        properties = ["read", "write", "notify", "indicate", "write-without-response"]

    class Service:
        uuid = "service"
        handle = 1
        characteristics = [Characteristic()]

    backend.get_services = AsyncMock(return_value=[Service()])
    client._connected = True
    client._current_device = ADDRESS
    client._client = backend

    services = await client.discover_services()
    assert services[0].characteristics[0].properties == list(GATTProperty)
    assert (await client.read_characteristic(UUID)).value == b"read"
    assert (await client.write_characteristic(UUID, b"x", response=False)).success is True

    callback = MagicMock()
    assert (await client.start_notification(UUID, callback)).success is True
    notification_callback = backend.start_notify.call_args.args[1]
    notification_callback("sender", bytearray(b"event"))
    callback.assert_called_once_with(b"event")
    assert (await client.stop_notification(UUID)).success is True

    assert (await client.disconnect()).success is True
    backend.disconnect.assert_awaited_once()


async def test_gatt_client_errors_are_returned() -> None:
    client = GATTClient()
    client._connected = True
    client._current_device = ADDRESS
    backend = MagicMock()
    backend.read_gatt_char = AsyncMock(side_effect=RuntimeError("read failed"))
    backend.write_gatt_char = AsyncMock(side_effect=RuntimeError("write failed"))
    backend.start_notify = AsyncMock(side_effect=RuntimeError("notify failed"))
    backend.stop_notify = AsyncMock(side_effect=RuntimeError("stop failed"))
    backend.disconnect = AsyncMock(side_effect=RuntimeError("disconnect failed"))
    client._client = backend

    assert (await client.read_characteristic(UUID)).error == "read failed"
    assert (await client.write_characteristic(UUID, b"x")).error == "write failed"
    assert (await client.start_notification(UUID, MagicMock())).error == "notify failed"
    assert (await client.stop_notification(UUID)).error == "stop failed"
    assert (await client.disconnect()).error == "disconnect failed"


def test_gatt_uuid_and_serialization_helpers() -> None:
    client = GATTClient()
    assert client.get_service_name("00001800-0000-1000-8000-00805F9B34FB") == "Generic Access"
    assert client.get_characteristic_name(UUID) == "Device Name"
    assert client.get_characteristic_name("unknown") == "Unknown Characteristic"
