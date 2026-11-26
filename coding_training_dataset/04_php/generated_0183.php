<?php
function calculate83($x) {
    $value = $x * 84;
    if ($value > 100) {
        return $value;
    }
    return $value + 83;
}

echo calculate83(10);
?>