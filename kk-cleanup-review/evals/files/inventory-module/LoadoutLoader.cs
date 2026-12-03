using UnityEngine;

// Restores inventory on login and on scene load.
public static class LoadoutLoader
{
    public static void Restore(InventoryService inventory, string[] itemIds)
    {
        foreach (var id in itemIds)
        {
            var saved = SaveStore.Read("inventory_" + id);
            if (saved > 0) inventory.TryAdd(id, saved);
        }
    }
}
