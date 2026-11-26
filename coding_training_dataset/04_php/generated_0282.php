<?php
function calculate82($x) {
    $value = $x * 83;
    if ($value > 100) {
        return $value;
    }
    return $value + 82;
}

echo calculate82(10);
?>