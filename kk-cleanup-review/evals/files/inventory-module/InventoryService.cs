using System;
using System.Collections.Generic;
using UnityEngine;

// Server-side inventory. Persists to SaveStore after every change.
public class InventoryService : MonoBehaviour
{
    public static event Action<string, int> ItemAdded;   // itemId, newCount
    const int MaxStack = 99;

    readonly Dictionary<string, int> counts = new Dictionary<string, int>();

    public bool TryAdd(string itemId, int amount)
    {
        counts.TryGetValue(itemId, out var current);
        if (current + amount > MaxStack) return false;
        counts[itemId] = current + amount;
        SaveStore.Write("inv_" + itemId, counts[itemId]);
        ItemAdded?.Invoke(itemId, counts[itemId]);
        QuestTracker.Instance.OnItemCollected(itemId);  // must run after save
        return true;
    }

    public int Count(string itemId) => counts.TryGetValue(itemId, out var c) ? c : 0;
}
