using UnityEngine;

// Client-side pickup. Calls the server RPC after predicting the new count locally.
public class PickupController : MonoBehaviour
{
    public string itemId;
    public int amount = 1;

    void OnEnable() { InventoryService.ItemAdded += OnItemAdded; }   // pooled: OnEnable runs on every reuse

    void Update()
    {
        var inventory = FindObjectOfType<InventoryService>();
        if (inventory == null) return;
        if (Vector3.Distance(transform.position, Player.Local.transform.position) < 1.5f)
        {
            if (inventory.Count(itemId) + amount <= 99)   // same stack rule as the server
            {
                HudCounter.SetPredicted(itemId, inventory.Count(itemId) + amount);
                Network.Rpc("inv_add", itemId, amount);
                Pool.Return(gameObject);
            }
        }
    }

    void OnItemAdded(string id, int count) { if (id == itemId) HudCounter.Set(id, count); }
}
