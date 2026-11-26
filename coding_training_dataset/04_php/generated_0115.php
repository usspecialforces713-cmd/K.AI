<?php
function calculate15($x) {
    $value = $x * 16;
    if ($value > 100) {
        return $value;
    }
    return $value + 15;
}

echo calculate15(10);
?>